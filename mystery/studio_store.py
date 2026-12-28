"""Private memory of the story studio: stories with every revision, episodes, owner requests, leases, cooldowns, usage.

The GitHub repository is public, so unpublished stories never go there. They live in a private Cloudflare D1 database
(free plan) or, for tests and local work, in one SQLite file. Both speak the same SQL. No key or login is ever stored.

Safe updates without relying on multi-statement transactions: every important change is ONE conditional statement
whose number of changed rows is checked. An episode counts as stock only while its story is 'ready', and that is one write."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3

from . import studio_run as net
from .story_studio import BadConfig, Hold, Outage

SCHEMA = [q.strip() for q in (Path(__file__).with_name("studio_schema.sql")).read_text(encoding="utf-8").split(";\n") if q.strip()]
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


class CloudflareD1:
    def __init__(self, account, database, token):
        if not re.fullmatch("[a-fA-F0-9]{32}", account) or not re.fullmatch("[a-fA-F0-9-]{36}", database):
            raise BadConfig("wrong D1 account or database id")
        self.url, self.auth = D1.format(account, database), {"Authorization": "Bearer " + token}

    def run(self, sql, *args):
        got = net.post(self.url, self.auth, {"sql": sql, "params": [a if a is None else str(a) for a in args]})
        if got.get("success") is not True or not got.get("result"):
            raise Outage("the private store did not answer")
        first = got["result"][0]
        return first.get("results") or [], int((first.get("meta") or {}).get("changes") or 0)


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


class Store:
    def __init__(self, db, remote=False):
        self.db, self.remote = db, remote
        for sql in SCHEMA:
            db.run(sql)

    # ---- stories ----
    def create(self, s, now):
        "False when the same idea was already used: the unique key makes a double impossible, even for two jobs at once"
        body = scrub(json.dumps(s, ensure_ascii=False))
        _, n = self.db.run("INSERT OR IGNORE INTO stories (id,genre,status,stage,title,concept,idea_key,created,updated,data) VALUES (?,?,?,?,?,?,?,?,?,?)",
                           s["id"], s["genre"], s["status"], s["stage"], s.get("title", ""), s.get("concept", ""), s["id"], int(now), int(now), body)
        if n:
            s["version"] = 1
        return bool(n)

    def save(self, s, now):
        idea = key_of(s["concept"]) if s.get("concept") else s["id"]
        body = scrub(json.dumps({k: v for k, v in s.items() if k != "version"}, ensure_ascii=False))
        if len(body.encode()) > 1_800_000:
            raise Hold("the story record is too big for the private store")
        _, n = self.db.run("UPDATE OR IGNORE stories SET status=?,stage=?,title=?,concept=?,idea_key=?,updated=?,data=?,version=version+1 WHERE id=? AND version=?",
                           s["status"], s["stage"], s.get("title", ""), s.get("concept", ""), idea, int(now), body, s["id"], s["version"])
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

    def release(self, story_id, version, now):
        "the ONE statement that turns a checked story into stock, and gives it its place in the queue"
        _, n = self.db.run("UPDATE stories SET status='ready',stage='done',seq=(SELECT COALESCE(MAX(seq),0)+1 FROM stories),updated=?,version=version+1 WHERE id=? AND version=? AND status='working' AND stage='release'",
                           int(now), story_id, version)
        return n == 1

    def last_genre(self):
        rows, _ = self.db.run("SELECT genre FROM stories WHERE seq>0 AND status<>'withdrawn' ORDER BY seq DESC LIMIT 1")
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

    def queue(self):
        rows, _ = self.db.run("SELECT e.story_id,e.part,e.status,e.title,e.since,s.genre,s.title AS series,s.seq FROM episodes e JOIN stories s ON s.id=e.story_id WHERE s.status='ready' AND e.status<>'published' ORDER BY s.seq,e.part")
        return rows

    def stock(self):
        "evenings that can be shown without a gap"
        n = 0
        for row in self.queue():
            if row["status"] != "ready":
                continue
            n += 1
        return n

    def take(self, token, now):
        "the next episode for publishing. Only one job can win it; it is NOT published yet"
        rows = self.queue()
        if not rows or rows[0]["status"] != "ready":
            return None                                       # empty, or the evening before is still unconfirmed
        a = rows[0]
        _, n = self.db.run("UPDATE episodes SET status='publishing',token=?,since=? WHERE story_id=? AND part=? AND status='ready'",
                           token, int(now), a["story_id"], a["part"])
        if n != 1:
            return None
        got, _ = self.db.run("SELECT script FROM episodes WHERE story_id=? AND part=?", a["story_id"], a["part"])
        return dict(a, status="publishing", script=json.loads(got[0]["script"]))

    def confirm(self, story_id, part, token, now):
        "only the job that took the episode may call it published, and only after the post was really seen"
        _, n = self.db.run("UPDATE episodes SET status='published',since=? WHERE story_id=? AND part=? AND token=? AND status IN ('publishing','unclear')",
                           int(now), story_id, part, token)
        if n == 1:
            self.db.run("UPDATE stories SET status='published',updated=?,version=version+1 WHERE id=? AND NOT EXISTS (SELECT 1 FROM episodes WHERE story_id=? AND status<>'published')",
                        int(now), story_id, story_id)
        return n == 1

    def give_back(self, story_id, part, token, now):
        "the post certainly did not happen: the episode is stock again"
        _, n = self.db.run("UPDATE episodes SET status='ready',token='',since=? WHERE story_id=? AND part=? AND token=? AND status IN ('publishing','unclear')",
                           int(now), story_id, part, token)
        return n == 1

    def stale(self, now, hours):
        "a job died while publishing. Nobody knows whether it was posted, so a person must look: never guess, never post twice"
        self.db.run("UPDATE episodes SET status='unclear' WHERE status='publishing' AND since<?", int(now - hours * 3600))
        rows, _ = self.db.run("SELECT story_id,part,title,token FROM episodes WHERE status='unclear'")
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

    def answered(self, request_id, answer):
        _, n = self.db.run("UPDATE requests SET done=1,answer=? WHERE id=? AND done=0", answer[:300], request_id)
        return n == 1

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
                    day(now), provider, int(tokens_in), int(tokens_out), round(neurons, 1))

    def usage(self, provider, now):
        rows, _ = self.db.run("SELECT * FROM usage WHERE day=? AND provider=?", day(now), provider)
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
                self.db.run("UPDATE stories SET status='cleaned',data='{}',version=version+1 WHERE id=? AND status=? AND updated<?", row["id"], state, old)
                self.db.run("UPDATE episodes SET script='{}' WHERE story_id=? AND status='published'", row["id"])
                self.db.run("DELETE FROM episodes WHERE story_id=? AND status<>'published'", row["id"])
                self.db.run("DELETE FROM reports WHERE story_id=?", row["id"])
        if really:
            self.db.run("DELETE FROM usage WHERE day<?", day(now - days["usage"] * 86400))
            self.db.run("DELETE FROM requests WHERE done=1 AND at<?", int(now - days["usage"] * 86400))
        return out
