"""Private memory of the story studio: stories with every revision, episodes, owner requests, leases, cooldowns, usage.

The GitHub repository is public, so unpublished stories never go there. They live in a private Cloudflare D1 database
(free plan) or, for tests and local work, in one SQLite file. Both speak the same SQL. No key or login is ever stored.

Safe updates: every important change is ONE conditional statement whose number of changed rows is checked. Changes that
belong together go through batch(), which happens completely or not at all; each of its later statements also names the
state that the first one created, so a repeated or interrupted group can never do half of its work twice.
An episode counts as stock only while its story is 'ready', and that is one write."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import studio_run as net
from .story_studio import BadConfig, Hold, Outage

HERE = Path(__file__).parent
try:
    PACIFIC = ZoneInfo("America/Los_Angeles")            # knows summer and winter time
except ZoneInfoNotFoundError:                             # a machine without time zone data: winter time, at most one hour too careful
    PACIFIC = timezone(timedelta(hours=-8))


def statements(path):
    return [q.strip().rstrip(";") for q in re.sub(r"^--.*$", "", path.read_text(encoding="utf-8"), flags=re.M).split(";\n") if q.strip()]


MIGRATIONS = [("0001_base", HERE / "studio_schema.sql")] + [(p.stem, p) for p in sorted((HERE / "studio_migrations").glob("*.sql"))]
D1 = "https://api.cloudflare.com/client/v4/accounts/{}/d1/database/{}/query"
SECRET = re.compile(r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|AIza[\w-]{30,}|gsk_\w{20,}|sk-ant-[\w-]{20,}|EAA[A-Za-z0-9]{30,}|\b\d{8,10}:[\w-]{35}\b|Bearer\s+[\w.-]{20,})")
KEYS = ("GEMINI_API_KEY", "GROQ_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "CF_API_TOKEN", "CF_ACCOUNT_ID", "BOT_TOKEN",
        "OWNER_CHAT_ID", "STUDIO_D1_TOKEN", "GITHUB_TOKEN")


class SameIdea(Exception):
    """The unique key of the ideas refused a second story with the same concept."""


class Changed(Exception):
    """Somebody else saved this story in the meantime. Load it again."""


def scrub(text):
    "last line of defence: a key can never reach the archive, a report or Telegram"
    for name in KEYS:
        value = os.getenv(name) or ""
        if len(value) >= 6:
            text = text.replace(value, "[removed]")
    return SECRET.sub("[removed]", text)


def key_of(text):
    "same words = same key, whatever the spaces, punctuation and capitals"
    return hashlib.sha256("".join(re.findall(r"[\w\u0900-\u097F]+", (text or "").lower())).encode()).hexdigest()[:32]


class SQLite:
    def __init__(self, path):
        self.db = sqlite3.connect(str(path), timeout=20, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        if str(path) != ":memory:":
            os.chmod(path, 0o600)

    def run(self, sql, *args):
        # D1's web door takes every value as text, so the local file is fed the same way
        cur = self.db.execute(sql, [a if a is None else str(a) for a in args])
        rows = [dict(r) for r in cur.fetchall()] if cur.description else []
        return rows, max(cur.rowcount, 0)

    def batch(self, rows):
        "[(sql, value, ...)] -> [(rows, changes)]. All of them or none"
        self.db.execute("BEGIN IMMEDIATE")
        try:
            out = [self.run(*row) for row in rows]
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")
        return out


class CloudflareD1:
    def __init__(self, account, database, token):
        if not re.fullmatch("[a-fA-F0-9]{32}", account) or not re.fullmatch("[a-fA-F0-9-]{36}", database):
            raise BadConfig("wrong D1 account or database id")
        self.url, self.auth = D1.format(account, database), {"Authorization": "Bearer " + token}

    def _ask(self, body, count):
        got = net.post(self.url, self.auth, body)
        rows = got.get("result")
        if got.get("success") is not True or not isinstance(rows, list) or len(rows) != count or any(r.get("success") is False for r in rows):
            raise Outage("the private store did not answer")
        return [(r.get("results") or [], int((r.get("meta") or {}).get("changes") or 0)) for r in rows]

    @staticmethod
    def _one(sql, args):
        return {"sql": sql, "params": [a if a is None else str(a) for a in args]}

    def run(self, sql, *args):
        return self._ask(self._one(sql, args), 1)[0]

    def batch(self, rows):
        "D1 runs the statements of one batch as one transaction (developers.cloudflare.com/d1/worker-api/d1-database/#batch)"
        return self._ask({"batch": [self._one(sql, args) for sql, *args in rows]}, len(rows))


def connect(path=None):
    "STUDIO_D1_ID set: the private Cloudflare database. Otherwise a local file"
    if path is None and os.getenv("STUDIO_D1_ID"):
        token = os.getenv("STUDIO_D1_TOKEN") or os.getenv("CF_API_TOKEN")
        if not token or not os.getenv("CF_ACCOUNT_ID"):
            raise BadConfig("the private store needs CF_ACCOUNT_ID and a token with D1 permission")
        return Store(CloudflareD1(os.environ["CF_ACCOUNT_ID"], os.environ["STUDIO_D1_ID"], token), remote=True)
    return Store(SQLite(path or os.getenv("STUDIO_DB") or ":memory:"))


def day(now):
    return datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")


def usage_day(provider, now):
    "the day by which the provider itself counts: Google's allowance starts again at midnight Pacific time, the others at midnight UTC"
    return datetime.fromtimestamp(now, PACIFIC).strftime("%Y-%m-%d") if provider == "gemini" else day(now)


class Store:
    def __init__(self, db, remote=False):
        self.db, self.remote = db, remote
        self.migrate()

    def migrate(self):
        "every numbered file runs exactly once. Old stories stay readable: new facts are optional or get a default"
        self.db.run("CREATE TABLE IF NOT EXISTS studio_migrations (version TEXT PRIMARY KEY, at INTEGER NOT NULL)")
        done = lambda: {r["version"] for r in self.db.run("SELECT version FROM studio_migrations")[0]}
        have = done()
        for name, path in MIGRATIONS:
            if name in have:
                continue
            try:
                self.db.batch([(sql,) for sql in statements(path)] + [("INSERT INTO studio_migrations (version,at) VALUES (?,?)", name, int(time.time()))])
            except Exception:
                if name not in done():                    # not simply another job that was faster
                    raise

    # ---- stories ----
    def create(self, s, now):
        "False when the same idea was already used: the unique key makes a double impossible, even for two jobs at once"
        _, n = self.db.run(*self._create(s, now))
        if n:
            s["version"] = 1
        return bool(n)

    def _create(self, s, now, after=None):
        "A replacement must insert or abort the batch, including the withdrawal."
        only = (" WHERE EXISTS (SELECT 1 FROM stories WHERE id=? AND version=? AND decision_id=?)", *after) if after else ("",)
        insert = "INSERT" if after else "INSERT OR IGNORE"
        return (insert + " INTO stories (id,genre,status,stage,title,concept,idea_key,created,updated,form,data) SELECT ?,?,?,?,?,?,?,?,?,?,?" + only[0],
                s["id"], s["genre"], s["status"], s["stage"], s.get("title", ""), s.get("concept", ""), s["id"], int(now), int(now), s.get("form", ""), scrub(json.dumps(s, ensure_ascii=False)), *only[1:])

    def _save(self, s, now, only="", decision_id=""):
        idea = key_of(s["concept"]) if s.get("concept") else s["id"]
        body = scrub(json.dumps({k: v for k, v in s.items() if k != "version"}, ensure_ascii=False))
        if len(body.encode()) > 1_800_000:
            raise Hold("the story record is too big for the private store")
        return ("UPDATE OR IGNORE stories SET status=?,stage=?,title=?,concept=?,idea_key=?,build=?,updated=?,data=?,decision_id=?,version=version+1 WHERE id=? AND version=?" + only,
                s["status"], s["stage"], s.get("title", ""), s.get("concept", ""), idea, json.dumps(s["build"]) if s.get("build") else "", int(now), body, decision_id, s["id"], s["version"])

    def decide(self, s, now, *, request="", answer="", message="", withdraw=False, fresh=None):
        """The owner's decision in one piece: the story, its episodes, a new story, the 'done' mark and the answer.
        -> False when an episode is already out. Changed when somebody else saved the story in the meantime."""
        nothing_out = " AND NOT EXISTS (SELECT 1 FROM episodes x WHERE x.story_id=stories.id AND x.status<>'ready')" if withdraw else ""
        # A competing save can reach version + 1. Only this write can set this
        # marker, so a failed compare-and-swap makes every later statement a no-op.
        mutation = secrets.token_hex(16)
        now_is = (s["id"], s["version"] + 1, mutation)
        reached = "EXISTS (SELECT 1 FROM stories WHERE id=? AND version=? AND decision_id=?)"
        claim = self._save(s, now, nothing_out, mutation)
        if fresh:
            # Do not start a withdrawal if a generated ID is taken. Changed
            # leaves the request pending so a later run can draw a new ID.
            sql, *params = claim
            claim = (sql + " AND NOT EXISTS (SELECT 1 FROM stories WHERE id=? OR idea_key=?)",
                     *params, fresh["id"], fresh["id"])
        rows = [claim]
        if withdraw:
            rows.append(("DELETE FROM episodes WHERE story_id=? AND " + reached, s["id"], *now_is))
        if fresh:
            rows.append(self._create(fresh, now, now_is))
        if request:
            rows.append(("UPDATE requests SET done=1,answer=? WHERE id=? AND done=0 AND " + reached, answer[:300], request, *now_is))
        if message:
            rows.append(("INSERT OR IGNORE INTO outbox (id,story_id,body,at) SELECT ?,'',?,? WHERE " + reached, "answer:" + request, scrub(message), int(now), *now_is))
        got = self.db.batch(rows)
        if got[0][1] != 1:
            if withdraw and self.db.run("SELECT 1 AS x FROM episodes WHERE story_id=? AND status<>'ready' LIMIT 1", s["id"])[0]:
                return False
            raise Changed(s["id"])
        s["version"] += 1
        if fresh:
            if got[1 + bool(withdraw)][1] != 1:
                raise Hold("could not create the new story")
            fresh["version"] = 1
        return True

    def save(self, s, now):
        _, n = self.db.run(*self._save(s, now))
        if n != 1:
            rows, _ = self.db.run("SELECT version FROM stories WHERE id=?", s["id"])
            if rows and int(rows[0]["version"]) == s["version"]:
                raise SameIdea("this idea was already used by another story")
            raise Changed(s["id"])
        s["version"] += 1

    def _story(self, row):
        return dict(json.loads(row["data"]), status=row["status"], stage=row["stage"], version=int(row["version"]), seq=int(row["seq"]))

    def load(self, story_id):
        rows, _ = self.db.run("SELECT data,status,stage,version,seq FROM stories WHERE id=?", story_id)
        return self._story(rows[0]) if rows else None

    def find(self, *states):
        marks = ",".join("?" * len(states))
        rows, _ = self.db.run(f"SELECT data,status,stage,version,seq FROM stories WHERE status IN ({marks}) ORDER BY created", *states)
        return [self._story(r) for r in rows]

    def ideas(self, most=60):
        rows, _ = self.db.run("SELECT id,title,concept,genre,status FROM stories WHERE concept<>'' ORDER BY created DESC LIMIT ?", most)
        return rows

    def builds(self, most, but=""):
        "the structures of the last stories, also of cleaned ones"
        rows, _ = self.db.run("SELECT build FROM stories WHERE build<>'' AND id<>? ORDER BY created DESC,rowid DESC LIMIT ?", but, most)
        return [json.loads(r["build"]) for r in rows]

    def forms(self, most):
        rows, _ = self.db.run("SELECT form FROM stories WHERE form<>'' ORDER BY created DESC,rowid DESC LIMIT ?", most)
        return [r["form"] for r in rows]

    def release(self, story_id, version, now):
        "the ONE statement that turns a checked story into stock, and gives it its place in the queue"
        _, n = self.db.run("UPDATE stories SET status='ready',stage='done',seq=(SELECT COALESCE(MAX(seq),0)+1 FROM stories),updated=?,version=version+1 WHERE id=? AND version=? AND status='working' AND stage='release'",
                           int(now), story_id, version)
        return n == 1

    def last_genre(self):
        from .studio_rules import RULES
        genres = RULES["genres"]
        rows, _ = self.db.run("SELECT genre FROM stories WHERE seq>0 AND status<>'withdrawn' AND genre IN (" + ",".join("?" for _ in genres) + ") ORDER BY seq DESC LIMIT 1", *genres)
        return rows[0]["genre"] if rows else self.get("last_live_genre")

    def put_report(self, story_id, version, summary, markdown):
        "the readable form for the Telegram bot"
        self.db.run("INSERT INTO reports (story_id,version,summary,markdown) VALUES (?,?,?,?) ON CONFLICT(story_id) DO UPDATE SET version=excluded.version,summary=excluded.summary,markdown=excluded.markdown",
                    story_id, version, scrub(summary), scrub(markdown))

    # ---- episodes ----
    def put_episode(self, story_id, part, title, script, now):
        "safe to repeat. False: these words already belong to another episode"
        text = " ".join(s.get("narration", "") for s in script["shots"])
        self.db.run("INSERT OR IGNORE INTO episodes (story_id,part,status,text_key,title,script,since) VALUES (?,?,'ready',?,?,?,?)",
                    story_id, part, key_of(text), title, scrub(json.dumps(script, ensure_ascii=False)), int(now))
        rows, _ = self.db.run("SELECT text_key FROM episodes WHERE story_id=? AND part=?", story_id, part)
        return bool(rows) and rows[0]["text_key"] == key_of(text)

    def queue(self, slot=None):
        query = "SELECT e.story_id,e.part,e.status,e.title,e.since,s.genre,s.title AS series,s.seq FROM episodes e JOIN stories s ON s.id=e.story_id WHERE s.status='ready' AND e.status<>'published'"
        args = ()
        if slot is not None:
            from .studio_rules import TYPES
            if slot not in ("morning", "evening"):
                raise ValueError("unknown publishing slot")
            args = tuple(g for g, t in TYPES.items() if t["slot"] == slot)
            query += " AND s.genre IN (" + ",".join("?" for _ in args) + ")"
        rows, _ = self.db.run(query + " ORDER BY s.seq,e.part", *args)
        return rows

    def coverage(self, slot="evening"):
        """What the reserve is really worth. An unconfirmed episode blocks everything behind it (the order is never broken).
        evenings = can be shown one after another from now on; prepared = finished episodes, also blocked ones"""
        rows, blocked = self.queue(slot), False
        out = dict(prepared=0, evenings=0, blocked=0, publishing=0, unclear=0, stories=len({r["story_id"] for r in rows}), next=bool(rows) and rows[0]["status"] == "ready")
        for row in rows:
            if row["status"] == "ready":
                out["prepared"] += 1
                out["blocked" if blocked else "evenings"] += 1
            else:
                out[row["status"]] += 1
                blocked = blocked or row["status"] == "unclear"
        return out

    def stock(self):
        "evenings that can be shown without a gap and without a person's help"
        return self.coverage()["evenings"]

    def take(self, token, now, *, slot="evening"):
        "the next episode for publishing. Only one job can win it; it is NOT published yet"
        if not token:
            return None
        rows = self.queue(slot)
        if not rows or rows[0]["status"] != "ready":
            return None                                       # empty, or the evening before is still unconfirmed
        a = rows[0]
        _, n = self.db.run("UPDATE episodes SET status='publishing',token=?,attempt_id=?,since=? WHERE story_id=? AND part=? AND status='ready'",
                           token, secrets.token_hex(12), int(now), a["story_id"], a["part"])
        if n != 1:
            return None
        got, _ = self.db.run("SELECT script FROM episodes WHERE story_id=? AND part=?", a["story_id"], a["part"])
        return dict(a, status="publishing", script=json.loads(got[0]["script"]))

    def confirm(self, story_id, part, token, now, *, attempt=None):
        """Only the job that took the episode may call it published, and only after the post was really seen.
        Asking again with the same token is a success too, and completes a story that an interruption left open."""
        if not token:
            return False
        guard = " AND attempt_id=?" if attempt is not None else ""
        identity = (story_id, part, token) + ((attempt,) if attempt is not None else ())
        confirmed = "EXISTS (SELECT 1 FROM episodes WHERE story_id=? AND part=? AND token=? AND status='published'" + guard + ")"
        self.db.batch([
            ("UPDATE episodes SET status='published',since=? WHERE story_id=? AND part=? AND token=? AND status IN ('publishing','unclear')" + guard, int(now), *identity),
            ("UPDATE stories SET status='published',updated=?,version=version+1 WHERE id=? AND status='ready' AND " + confirmed +
             " AND NOT EXISTS (SELECT 1 FROM episodes WHERE story_id=? AND status<>'published')",
             int(now), story_id, *identity, story_id)])
        return bool(self.db.run("SELECT 1 AS x FROM episodes WHERE story_id=? AND part=? AND token=? AND status='published'" + guard, *identity)[0])

    def episode(self, story_id, part):
        rows, _ = self.db.run("SELECT status,token,title,since,attempt_id FROM episodes WHERE story_id=? AND part=?", story_id, part)
        return rows[0] if rows else None

    def give_back(self, story_id, part, token, now, *, attempt=None):
        "the post certainly did not happen: the episode is stock again"
        if not token:
            return False
        guard = " AND attempt_id=?" if attempt is not None else ""
        _, n = self.db.run("UPDATE episodes SET status='ready',token='',since=? WHERE story_id=? AND part=? AND token=? AND status IN ('publishing','unclear')" + guard,
                           int(now), story_id, part, token, *((attempt,) if attempt is not None else ()))
        return n == 1

    def stale(self, now, hours):
        "a job died while publishing. Nobody knows whether it was posted, so a person must look: never guess, never post twice"
        self.db.run("UPDATE episodes SET status='unclear' WHERE status='publishing' AND since<?", int(now - hours * 3600))
        rows, _ = self.db.run("SELECT story_id,part,title,token,since FROM episodes WHERE status='unclear'")
        return rows

    def withdraw_episodes(self, story_id):
        "takes unpublished episodes out of the stock. Refused (False) when one is already out or on its way"
        _, n = self.db.run("DELETE FROM episodes WHERE story_id=? AND NOT EXISTS (SELECT 1 FROM episodes x WHERE x.story_id=? AND x.status<>'ready')", story_id, story_id)
        rows, _ = self.db.run("SELECT COUNT(*) AS n FROM episodes WHERE story_id=?", story_id)
        return int(rows[0]["n"]) == 0

    # ---- owner requests (written by the Telegram bot) ----
    def request(self, request_id, story_id, action, note, now):
        _, n = self.db.run("INSERT OR IGNORE INTO requests (id,story_id,action,note,at) VALUES (?,?,?,?,?)", request_id, story_id, action, note[:500], int(now))
        return n == 1

    def requests(self):
        rows, _ = self.db.run("SELECT * FROM requests WHERE done=0 ORDER BY at,id")
        return rows

    def answered(self, request_id, answer, message="", now=0):
        "the 'done' mark and the message to the owner belong together"
        got = self.db.batch([("UPDATE requests SET done=1,answer=? WHERE id=? AND done=0", answer[:300], request_id)] +
                            ([("INSERT OR IGNORE INTO outbox (id,story_id,body,at) VALUES (?,'',?,?)", "answer:" + request_id, scrub(message), int(now))] if message else []))
        return got[0][1] == 1

    # ---- messages to the owner: kept until Telegram has accepted them ----
    def post(self, key, body, now):
        "the same key is sent only once"
        return self.db.run("INSERT OR IGNORE INTO outbox (id,story_id,body,at) VALUES (?,'',?,?)", key, scrub(body), int(now))[1] == 1

    def unsent(self, now):
        "finished stories that nobody was told about are found here again, also after a crash"
        self.db.run("INSERT OR IGNORE INTO outbox (id,story_id,at) SELECT 'story:'||id||':'||version,id,? FROM stories WHERE status IN ('ready','held','rejected') AND NOT EXISTS (SELECT 1 FROM outbox o WHERE o.id='story:'||stories.id||':'||stories.version)", int(now))
        return self.db.run("SELECT id,story_id,body,tries FROM outbox WHERE sent=0 ORDER BY at,id")[0]

    def was_sent(self, key, now, good=True):
        self.db.run("UPDATE outbox SET tries=tries+1,sent=? WHERE id=?", int(now) if good else 0, key)

    # ---- one job at a time ----
    def lease(self, name, owner, now, seconds):
        _, n = self.db.run("INSERT INTO leases (name,owner,until) VALUES (?,?,?) ON CONFLICT(name) DO UPDATE SET owner=excluded.owner,until=excluded.until WHERE leases.until<? OR leases.owner=excluded.owner",
                           name, owner, int(now + seconds), int(now))
        return n == 1

    def unlease(self, name, owner):
        self.db.run("DELETE FROM leases WHERE name=? AND owner=?", name, owner)

    # ---- providers ----
    def cool(self, name, until, reason):
        self.db.run("INSERT INTO cooldowns (name,until,reason) VALUES (?,?,?) ON CONFLICT(name) DO UPDATE SET until=excluded.until,reason=excluded.reason", name, int(until), reason)

    def cooling(self, name, now):
        rows, _ = self.db.run("SELECT until,reason FROM cooldowns WHERE name=? AND until>?", name, int(now))
        return rows[0] if rows else None

    def cooldowns(self, now):
        return self.db.run("SELECT * FROM cooldowns WHERE until>? ORDER BY name", int(now))[0]

    def warm(self, provider):
        self.db.run("DELETE FROM cooldowns WHERE name=? OR name LIKE ?", provider, provider + "/%")

    def add_usage(self, provider, now, tokens_in, tokens_out, neurons=0):
        self.db.run("INSERT INTO usage (day,provider,calls,tokens_in,tokens_out,neurons) VALUES (?,?,1,?,?,?) ON CONFLICT(day,provider) DO UPDATE SET calls=calls+1,tokens_in=tokens_in+excluded.tokens_in,tokens_out=tokens_out+excluded.tokens_out,neurons=neurons+excluded.neurons",
                    usage_day(provider, now), provider, int(tokens_in), int(tokens_out), round(neurons, 1))

    def reserve(self, provider, now, cap, tokens_in, tokens_out, neurons):
        """Books the most that a question can cost BEFORE it is asked, in one conditional write, so two jobs can never both
        take the last free call. -> False when it does not fit any more"""
        when, num = usage_day(provider, now), "CAST(? AS REAL)"          # values arrive as text, so numbers are named as numbers
        got = self.db.batch([
            ("INSERT OR IGNORE INTO usage (day,provider) VALUES (?,?)", when, provider),
            (f"UPDATE usage SET calls=calls+1,tokens_in=tokens_in+CAST(? AS INTEGER),tokens_out=tokens_out+CAST(? AS INTEGER),neurons=neurons+{num} WHERE day=? AND provider=? AND calls+1<={num} AND tokens_in+tokens_out+{num}<={num} AND neurons+{num}<={num}",
             int(tokens_in), int(tokens_out), neurons, when, provider, cap.get("calls", 1e9), int(tokens_in) + int(tokens_out), cap.get("tokens", 1e12), neurons, cap.get("neurons", 1e12))])
        return got[1][1] == 1

    def settle(self, provider, now, tokens_in, tokens_out, neurons):
        "afterwards: the difference between what was booked and what was really used (usually negative)"
        self.db.run("UPDATE usage SET tokens_in=MAX(0,tokens_in+CAST(? AS INTEGER)),tokens_out=MAX(0,tokens_out+CAST(? AS INTEGER)),neurons=MAX(0,ROUND(neurons+CAST(? AS REAL),1)) WHERE day=? AND provider=?",
                    int(tokens_in), int(tokens_out), neurons, usage_day(provider, now), provider)

    def usage(self, provider, now):
        rows, _ = self.db.run("SELECT * FROM usage WHERE day=? AND provider=?", usage_day(provider, now), provider)
        return rows[0] if rows else dict(calls=0, tokens_in=0, tokens_out=0, neurons=0)

    # ---- small facts ----
    def get(self, key):
        rows, _ = self.db.run("SELECT value FROM meta WHERE key=?", key)
        return rows[0]["value"] if rows else None

    def set(self, key, value, now):
        self.db.run("INSERT INTO meta (key,value,at) VALUES (?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,at=excluded.at", key, scrub(str(value)), int(now))

    def add_performance(self, story_id, part, platform, when, **numbers):
        "real numbers only, typed in or read from the platform; unknown stays empty"
        cols = ("views", "watched_10s", "completed", "comments")
        self.db.run("INSERT INTO performance (story_id,part,platform,day,views,watched_10s,completed,comments) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(story_id,part,platform,day) DO UPDATE SET views=COALESCE(excluded.views,views),watched_10s=COALESCE(excluded.watched_10s,watched_10s),completed=COALESCE(excluded.completed,completed),comments=COALESCE(excluded.comments,comments)",
                    story_id, part, platform, when, *(numbers.get(c) for c in cols))

    def cleanup(self, now, days, really=False):
        "old material that nobody needs any more. Ready stories and their unpublished episodes are never touched"
        out = {}
        for state, age in (("rejected", days["rejected"]), ("withdrawn", days["rejected"]), ("published", days["published"]), ("paused", days["paused"])):
            old = int(now - age * 86400)
            rows, _ = self.db.run("SELECT id FROM stories WHERE status=? AND updated<?", state, old)
            out[state] = len(rows)
            for row in rows if really else []:
                # the idea and the title stay, so the same story is never written again; the texts go
                self.db.batch([("UPDATE stories SET status='cleaned',data='{}',version=version+1 WHERE id=? AND status=? AND updated<?", row["id"], state, old), *self._sweep(row["id"])])
        if really:
            for row in self.db.run("SELECT id FROM stories WHERE status='cleaned' AND (EXISTS (SELECT 1 FROM reports r WHERE r.story_id=stories.id) OR EXISTS (SELECT 1 FROM episodes e WHERE e.story_id=stories.id AND e.status<>'published'))")[0]:
                self.db.batch(self._sweep(row["id"]))     # an earlier cleanup was interrupted
            self.db.run("DELETE FROM outbox WHERE sent>0 AND at<?", int(now - days["usage"] * 86400))
            self.db.run("DELETE FROM usage WHERE day<?", day(now - days["usage"] * 86400))
            self.db.run("DELETE FROM requests WHERE done=1 AND at<?", int(now - days["usage"] * 86400))
        return out

    @staticmethod
    def _sweep(story_id):
        "only ever for a story that really is 'cleaned'; a story that was approved at the last moment keeps everything"
        really = "EXISTS (SELECT 1 FROM stories WHERE id=? AND status='cleaned')"
        return [(sql + really, story_id, story_id) for sql in ("UPDATE episodes SET script='{}' WHERE story_id=? AND status='published' AND ", "DELETE FROM episodes WHERE story_id=? AND status<>'published' AND ", "DELETE FROM reports WHERE story_id=? AND ")]

