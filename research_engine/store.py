"""All research data behind one door. The database is Cloudflare D1 or a local SQLite file, with the same SQL.
A later move to another database or to vector search only has to replace `connect` and `Retriever` (retrieve.py)."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re

from mystery.story_studio import Hold
from mystery.studio_store import SQLite, connect as studio_connect, scrub, statements

from .check import honest
from .text import normal, similar, words
from .urls import canonical

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
MIGRATIONS = sorted((HERE / "migrations").glob("*.sql"))
TABLES = "sessions refs observations timeline metrics techniques ref_techniques feedback notes concepts uses episodes episode_uses results experiments reports jobs library".split()
SCORES = "interest hook story narration animation ending".split()
YESNO = "next_episode watch_again would_share".split()
WORDS = "favourite boring stopped_because stayed_because technique notes".split()
METRICS = {"retention_3s": "%", "retention_10s": "%", "avg_watch_seconds": "s", "avg_percent": "%", "completion": "%", "replays": "", "views": "", "comments": "", "shares": "", "followers": "", "returning_viewers": "", "series_continuation": "%"}


class Problem(ValueError):
    """The record was not stored. The text says what to correct."""


def dump(data):
    return scrub(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


def day(now):
    return datetime.fromtimestamp(now + 19800, timezone.utc).strftime("%Y-%m-%d")       # India time


def digest(*parts, n=12):
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:n]


def library():
    "the independently written techniques of the repository"
    return [dict(item) for path in sorted((HERE / "knowledge").glob("*.json")) for item in json.loads(path.read_text(encoding="utf-8"))["items"]]


def search_text(t):
    return " ".join(words(" ".join([t["name"], t.get("category", ""), t.get("explanation", ""), t.get("use", ""), t.get("example_hi", ""), " ".join(t.get("tags", [])), " ".join(t.get("genres", [])), " ".join(t.get("structure", []))])))


class Research:
    def __init__(self, db, now):
        "now: a function that returns seconds"
        self.db, self.run, self.now = db, db.run, lambda: int(now())
        if isinstance(db, SQLite):
            self.run("PRAGMA foreign_keys=ON")              # Cloudflare D1 always does this
        self.migrate()

    # ---- set-up ----
    def migrate(self):
        "each file runs once; running it twice does no harm"
        self.run("CREATE TABLE IF NOT EXISTS research_migrations (version TEXT PRIMARY KEY, at INTEGER NOT NULL)")
        done = {r["version"] for r in self.run("SELECT version FROM research_migrations")[0]}
        for path in MIGRATIONS:
            if path.stem not in done:
                try:                                       # the whole file or nothing
                    self.db.batch([(sql,) for sql in statements(path)] + [("INSERT INTO research_migrations (version,at) VALUES (?,?)", path.stem, self.now())])
                except Exception:
                    if not self.run("SELECT 1 AS x FROM research_migrations WHERE version=?", path.stem)[0]:
                        raise                              # not simply another job that was faster

    def sync_library(self):
        "repository -> database. Status, uses and research results in the database are kept"
        items = library()
        version = digest(json.dumps(items, sort_keys=True), n=16)
        if self.run("SELECT 1 AS x FROM research_library WHERE version=? AND at=(SELECT MAX(at) FROM research_library)", version)[0]:
            return 0
        for t in items:
            self.run("INSERT INTO research_techniques (id,kind,name,data,search,updated) VALUES (?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET kind=excluded.kind,name=excluded.name,data=excluded.data,search=excluded.search,updated=excluded.updated",
                     t["id"], t["kind"], t["name"], dump(t), search_text(t), self.now())
        self.run("INSERT INTO research_library (version,items,at) VALUES (?,?,?) ON CONFLICT(version) DO UPDATE SET at=excluded.at", version, len(items), self.now())
        return len(items)

    def techniques(self, *kinds, genre=None):
        marks = f"WHERE t.kind IN ({','.join('?' * len(kinds))})" if kinds else ""
        scope = " AND r.genre=?" if genre else ""
        rows, _ = self.run(f"""SELECT t.id,t.kind,t.name,t.origin,t.status,t.uses,t.last_used,t.data,t.search,
            (SELECT COUNT(*) FROM research_ref_techniques x JOIN research_refs r ON r.id=x.ref_id WHERE x.technique_id=t.id AND r.status='approved'{scope}) AS refs
            FROM research_techniques t {marks} ORDER BY t.id""", *((genre,) if genre else ()), *kinds)
        return [dict(json.loads(r["data"]), **{k: r[k] for k in ("id", "kind", "name", "origin", "status", "search")}, uses=int(r["uses"]), refs=int(r["refs"]), last_used=int(r["last_used"] or 0)) for r in rows]

    # ---- sessions ----
    def start(self, objective, genre=""):
        open_now, _ = self.run("SELECT * FROM research_sessions WHERE status='open' ORDER BY started DESC LIMIT 1")
        if open_now and open_now[0]["genre"] == genre and day(int(open_now[0]["started"])) == day(self.now()):
            return open_now[0]["id"]
        self.run("UPDATE research_sessions SET status='closed',ended=? WHERE status='open'", self.now())
        sid = f"S{day(self.now()).replace('-', '')}-{digest(objective, genre, self.now(), n=4)}"
        self.run("INSERT OR IGNORE INTO research_sessions (id,objective,genre,started) VALUES (?,?,?,?)", sid, objective[:300], genre, self.now())
        return sid

    def session(self):
        rows, _ = self.run("SELECT id FROM research_sessions WHERE status='open' ORDER BY started DESC LIMIT 1")
        return rows[0]["id"] if rows else None

    def end(self):
        return self.run("UPDATE research_sessions SET status='closed',ended=? WHERE status='open'", self.now())[1]

    # ---- references ----
    def submit(self, link="", own_item="", focus="everything"):
        "-> (record id, True when it is new). Sending the same reel again only returns the old record"
        if link:
            platform, url = canonical(link)
            key = url
        elif re.fullmatch(r"[\w .:-]{3,80}", own_item or ""):
            platform, url, key = "own" if own_item.startswith("own:") else "file", "", own_item
        else:
            raise Problem("a link or the name of an own item is needed")
        rid, now = "R" + digest(key), self.now()
        _, n = self.run("INSERT OR IGNORE INTO research_refs (id,ref_key,session_id,platform,url,focus,created,updated) VALUES (?,?,?,?,?,?,?,?)", rid, key, self.session(), platform, url, focus, now, now)
        return rid, n == 1

    def ref(self, rid):
        rows, _ = self.run("SELECT * FROM research_refs WHERE id=?", rid)
        return dict(rows[0], data=json.loads(rows[0]["data"]), version=int(rows[0]["version"])) if rows else None

    def refs(self, *states, since=0):
        marks = ",".join("?" * len(states))
        rows, _ = self.run(f"SELECT * FROM research_refs WHERE status IN ({marks}) AND updated>=? ORDER BY updated DESC LIMIT 500", *states, since)
        return [dict(r, data=json.loads(r["data"])) for r in rows]

    def save_record(self, record, transcript=""):
        """Checks and stores one research record (schemas/reference.schema.json). The transcript is only compared, never stored.
        A second import replaces the first one completely, so repeating it is harmless."""
        wrong = honest(record, transcript, datetime.fromtimestamp(self.now() + 19800, timezone.utc).date())
        known = {r["id"] for r in self.run("SELECT id FROM research_techniques")[0]}
        wrong += [f"unknown technique {t['id']}" for t in record.get("techniques") or [] if t["id"] not in known] if not wrong else []
        if wrong:
            raise Problem("not stored:\n- " + "\n- ".join(wrong))
        ref, have, now = record["reference"], record["available"], self.now()
        rid, _ = self.submit(ref.get("url", ""), ref.get("own_item", ""))
        old = self.ref(rid)
        if old["status"] == "approved":
            raise Problem("this reference is already approved; reject it first to replace the analysis")
        access = "full" if have["video"] and have["audio"] else "partial" if any(have[k] for k in ("video", "audio", "transcript", "screenshots")) else "none"
        levels = [o["confidence"] for o in record["observations"] if o["origin"] != "owner"]
        sure = "low" if access == "none" or not levels else "medium" if access == "partial" or "low" in levels else "high"
        body = dict(structure=record.get("structure") or {}, subgenre=ref.get("subgenre", ""), published=ref.get("published", ""), method=ref["method"], available=have)
        _, n = self.run("UPDATE research_refs SET status=?,genre=?,language=?,creator=?,permission=?,access=?,has_video=?,has_audio=?,has_transcript=?,duration=?,confidence=?,data=?,updated=?,refresh_by=?,expires=?,version=version+1 WHERE id=? AND version=?",
                        "blocked" if access == "none" else "analysed", ref["genre"], ref["language"], ref.get("creator", ""), ref["permission"], access, int(have["video"]), int(have["audio"]), int(have["transcript"]),
                        ref.get("duration"), sure, dump(body), now, now + CONFIG["metric_days"] * 86400, now + 365 * 86400 if ref.get("url") else None, rid, old["version"])
        if n != 1:
            raise Problem("somebody else changed this reference at the same moment; please repeat")
        for table in ("observations", "timeline", "ref_techniques", "metrics"):
            self.run(f"DELETE FROM research_{table} WHERE ref_id=?", rid)
        for o in record["observations"]:
            self.run("INSERT OR IGNORE INTO research_observations (id,ref_id,origin,area,text,evidence,quote,confidence,created) VALUES (?,?,?,?,?,?,?,?,?)",
                     "O" + digest(rid, o["area"], normal(o["text"])), rid, o["origin"], o["area"], scrub(o["text"]) + (f" [engine: {o['engine']}]" if o.get("engine") else ""), o["evidence"], o.get("quote", ""), o["confidence"], now)
        for t in record.get("timeline") or []:
            self.run("INSERT INTO research_timeline (ref_id,start_s,end_s,curiosity,data) VALUES (?,?,?,?,?)", rid, t["start"], t["end"], t.get("curiosity", 0), dump({k: v for k, v in t.items() if k not in ("start", "end", "curiosity")}))
        for t in record.get("techniques") or []:
            self.run("INSERT OR IGNORE INTO research_ref_techniques (ref_id,technique_id,note,confidence) VALUES (?,?,?,?)", rid, t["id"], t.get("note", ""), t["confidence"])
        for m in record.get("metrics") or []:
            self.run("INSERT OR REPLACE INTO research_metrics (ref_id,name,value,seen_on,source,confidence,expires) VALUES (?,?,?,?,?,?,?)", rid, m["name"], m["value"], m["seen_on"], m["source"], m.get("confidence", "medium"), now + CONFIG["metric_days"] * 86400)
        if record.get("owner"):
            self.feedback(rid, record["owner"])
        return rid

    def decide(self, rid, yes):
        "only approved research counts as evidence later"
        _, n = self.run("UPDATE research_refs SET status=?,updated=?,version=version+1 WHERE id=? AND status IN ('analysed','approved','rejected') AND (?='rejected' OR access<>'none')",
                        "approved" if yes else "rejected", self.now(), rid, "approved" if yes else "rejected")
        self.seen()
        return n == 1

    def seen(self):
        "techniques shown by approved references are 'observed', wherever the approval was given (here or in Telegram)"
        self.run("UPDATE research_techniques SET status='observed',updated=? WHERE status='experimental' AND id IN (SELECT x.technique_id FROM research_ref_techniques x JOIN research_refs r ON r.id=x.ref_id WHERE r.status='approved')", self.now())

    def details(self, rid):
        ref = self.ref(rid)
        if ref:
            for name in ("observations", "timeline", "ref_techniques", "metrics", "feedback"):
                ref[name] = self.run(f"SELECT * FROM research_{name} WHERE ref_id=?", rid)[0]
        return ref

    # ---- the owner's taste ----
    def feedback(self, rid, answers):
        if not self.ref(rid):
            raise Problem("this reference is not known")
        rows = []
        for name, value in answers.items():
            if name in SCORES and isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 10:
                rows.append((name, value, ""))
            elif name in YESNO and isinstance(value, bool):
                rows.append((name, int(value), ""))
            elif name in WORDS and isinstance(value, str):
                rows.append((name, None, scrub(value)[:600]))
            else:
                raise Problem(f"'{name}' needs " + ("a number from 0 to 10" if name in SCORES else "yes or no" if name in YESNO else "to be one of: " + ", ".join(SCORES + YESNO + WORDS)))
        for name, score, text in rows:
            self.run("INSERT INTO research_feedback (ref_id,name,score,text,at) VALUES (?,?,?,?,?) ON CONFLICT(ref_id,name) DO UPDATE SET score=excluded.score,text=excluded.text,at=excluded.at", rid, name, score, text, self.now())

    def note(self, kind, text, genre="", origin="owner"):
        text = scrub(" ".join(text.split()))[:300]
        if kind not in ("like", "dislike", "mistake", "rule_idea") or len(text) < 5:
            raise Problem("a note is like, dislike, mistake or rule_idea, with a short text")
        self.run("INSERT OR IGNORE INTO research_notes (id,kind,genre,text,origin,at) VALUES (?,?,?,?,?,?)", "N" + digest(kind, genre, normal(text)), kind, genre, text, origin, self.now())

    def notes(self, *kinds, genre=None):
        scope = " AND genre IN ('',?)" if genre else ""
        return self.run(f"SELECT * FROM research_notes WHERE kind IN ({','.join('?' * len(kinds))}){scope} ORDER BY at DESC LIMIT 200", *kinds, *((genre,) if genre else ()))[0]

    def taste(self, genre=None):
        "owner's average interest for references that show a technique -> {technique: (average, how many)}"
        scope = " AND r.genre=?" if genre else ""
        rows, _ = self.run(f"""SELECT x.technique_id AS t, AVG(f.score) AS a, COUNT(*) AS n FROM research_feedback f JOIN research_ref_techniques x ON x.ref_id=f.ref_id
            JOIN research_refs r ON r.id=f.ref_id WHERE f.name='interest' AND r.status='approved'{scope} GROUP BY x.technique_id""", *((genre,) if genre else ()))
        return {r["t"]: (float(r["a"]), int(r["n"])) for r in rows}

    # ---- concepts and use ----
    def concepts(self, days=3650):
        rows, _ = self.run("SELECT * FROM research_concepts WHERE at>=? ORDER BY at DESC LIMIT 600", self.now() - days * 86400)
        return [dict(r, data=json.loads(r["data"])) for r in rows]

    def add_concept(self, concept, status="proposed", score=None):
        "False when the same premise is already there"
        key = digest(" ".join(sorted(set(words(concept["premise"])))), n=24)
        _, n = self.run("INSERT OR IGNORE INTO research_concepts (id,premise_key,genre,title,status,score,data,at) VALUES (?,?,?,?,?,?,?,?)", "C" + key[:12], key, concept["genre"], str(concept["title"])[:120], status, score, dump(concept), self.now())
        return n == 1, "C" + key[:12]

    def set_concept(self, cid, status, story_id="", score=None):
        return self.run("UPDATE research_concepts SET status=?,story_id=?,score=COALESCE(?,score) WHERE id=?", status, story_id, score, cid)[1] == 1

    def used(self, ids, story_id, genre):
        "counts a technique once per story, however often this is repeated"
        for tid in ids:
            if self.run("INSERT OR IGNORE INTO research_uses (technique_id,story_id,genre,at) SELECT id,?,?,? FROM research_techniques WHERE id=?", story_id, genre, self.now(), tid)[1]:
                self.run("UPDATE research_techniques SET uses=uses+1,last_used=? WHERE id=?", self.now(), tid)

    def episode(self, story_id, part, parts, *, genre="", form="", words=0, seconds=0, planned=(), used=None):
        """What one finished episode is made of. used=None: nobody checked it, so it says nothing about techniques.
        used={technique: the words that show it}. Safe to repeat."""
        now, known = self.now(), {t["id"]: t["kind"] for t in self.techniques()}
        hook = next((t for t in used or {} if known.get(t) == "hook"), "")
        self.db.batch([("INSERT INTO research_episodes (story_id,part,parts,genre,format,hook_type,words,seconds,checked,at) VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(story_id,part) DO UPDATE SET parts=excluded.parts,genre=excluded.genre,format=excluded.format,hook_type=excluded.hook_type,words=excluded.words,seconds=excluded.seconds,checked=excluded.checked,at=excluded.at",
                        story_id, part, parts, genre, form, hook, int(words), seconds, int(used is not None), now),
                       ("DELETE FROM research_episode_uses WHERE story_id=? AND part=?", story_id, part)] +
                      [("INSERT INTO research_episode_uses (story_id,part,technique_id,state,quote,at) VALUES (?,?,?,?,?,?)", story_id, part, t, state, scrub(str(quote))[:80], now)
                       for state, rows in (("planned", {t: "" for t in planned}), ("used", used or {})) for t, quote in rows.items() if t in known])

    # ---- our own numbers ----
    def result(self, item, platform, metric, value, when, source, story_id="", about=None, part=0):
        "part: the episode of the story. 0 only when the number belongs to a whole story or to a reel of its own"
        same = re.fullmatch(r"([a-z]{3}-\d{6}-[0-9a-f]{6}):(\d)", item)
        if same:
            story_id, part = same[1], int(same[2])
        if not str(part).isdigit() or int(part) > 8:
            raise Problem("the episode is a number from 1 to 8")
        if platform not in ("facebook", "instagram", "youtube") or metric not in METRICS:
            raise Problem("platform: facebook, instagram, youtube. metric: " + ", ".join(METRICS))
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", when) or when > day(self.now()) or not source.strip():
            raise Problem("a real date and the place where the number was read are needed")
        if not 0 <= float(value) <= (100 if METRICS[metric] == "%" and metric != "avg_percent" else 1e12):
            raise Problem("this value is impossible")
        self.run("INSERT INTO research_results (item,platform,metric,day,value,story_id,source,about,at,part) VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(item,platform,metric,day) DO UPDATE SET value=excluded.value,source=excluded.source,about=excluded.about,story_id=excluded.story_id,part=excluded.part,at=excluded.at",
                 item[:80], platform, metric, when, float(value), story_id, source[:120], dump(about or {}), self.now(), int(part))

    # ---- jobs: survive a crash, never run twice at once ----
    def job(self, kind, ref_id="", payload=""):
        jid = "J" + digest(kind, ref_id, payload)
        return self.run("INSERT OR IGNORE INTO research_jobs (id,kind,ref_id,payload,at) VALUES (?,?,?,?,?)", jid, kind, ref_id, scrub(payload), self.now())[1] == 1

    def next_job(self):
        self.run("UPDATE research_jobs SET state='failed',answer='stopped too often' WHERE state='working' AND until<? AND attempts>=?", self.now(), CONFIG["job"]["attempts"])
        rows, _ = self.run("SELECT * FROM research_jobs WHERE (state='queued' AND until<=?) OR (state='working' AND until<?) ORDER BY at LIMIT 1", self.now(), self.now())
        if not rows:
            return None
        j = rows[0]
        _, n = self.run("UPDATE research_jobs SET state='working',attempts=attempts+1,until=? WHERE id=? AND attempts=?", self.now() + CONFIG["job"]["lease_seconds"], j["id"], j["attempts"])
        return dict(j, attempts=int(j["attempts"]) + 1) if n == 1 else self.next_job()

    def job_done(self, j, answer, again=False):
        "again=True: temporary trouble, try later (at most three times)"
        retry = again and j["attempts"] < CONFIG["job"]["attempts"]
        state = "queued" if retry else "failed" if again else "done"
        self.run("UPDATE research_jobs SET state=?,answer=?,until=?,payload=CASE WHEN ?='queued' THEN payload ELSE '' END WHERE id=?", state, scrub(answer)[:900], self.now() + 1800 * j["attempts"] if retry else 0, state, j["id"])
        return state

    # ---- keeping only what may be kept ----
    def expire(self, really=False):
        now, out = self.now(), {}
        out["old public numbers"] = len(self.run("SELECT 1 AS x FROM research_metrics WHERE expires<?", now)[0])
        out["old references"] = len(self.run("SELECT 1 AS x FROM research_refs WHERE expires IS NOT NULL AND expires<? AND url<>''", now)[0])
        if really:
            self.run("DELETE FROM research_metrics WHERE expires<?", now)
            self.run("DELETE FROM research_observations WHERE origin='fact' AND ref_id IN (SELECT id FROM research_refs WHERE expires IS NOT NULL AND expires<?)", now)
            self.run("UPDATE research_observations SET quote='' WHERE ref_id IN (SELECT id FROM research_refs WHERE expires IS NOT NULL AND expires<?)", now)
            # the technique link and our own judgement stay; creator, address and facts about somebody else's video go
            self.run("UPDATE research_refs SET creator='',url='',data='{}',expires=NULL,version=version+1 WHERE expires IS NOT NULL AND expires<?", now)
        return out

    def backup(self):
        return {t: self.run(f"SELECT * FROM research_{t}")[0] for t in TABLES}

    def restore(self, data):
        "only into an empty database"
        if self.run("SELECT 1 AS x FROM research_refs LIMIT 1")[0]:
            raise Problem("the database is not empty")
        for table in TABLES:
            for row in data.get(table, []):
                cols = [c for c in row if re.fullmatch(r"[a-z_]+", c)]
                self.run(f"INSERT OR REPLACE INTO research_{table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", *(row[c] for c in cols))

    def counts(self):
        return {t: int(self.run(f"SELECT COUNT(*) AS n FROM research_{t}")[0][0]["n"]) for t in TABLES}


def connect(now, path=None):
    """STUDIO_D1_ID set: the private Cloudflare database, shared with the Story Studio. Otherwise a private local file."""
    if path is None and os.getenv("STUDIO_D1_ID"):
        store = Research(studio_connect().db, now)
    else:
        path = Path(path or os.getenv("RESEARCH_DB") or Path.home() / ".dadi-research" / "research.db")
        if str(path) != ":memory:":
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            root = HERE.parent.resolve()
            if root in path.resolve().parents:
                raise Hold("the research file must not lie inside the public repository")
        store = Research(SQLite(path), now)
    store.sync_library()
    return store

