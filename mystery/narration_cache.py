"""Private, bounded D1 checkpoints shared by both preview slots.
Only validated PCM is saved. Publish a manifest last; partial writes are never reused.
"""
import base64
import hashlib
import json
import os
import re
import secrets
import time
from contextlib import contextmanager

from .studio_store import connect

PROVIDER = "gacrux"
LEASE = "private-narration"
TTL = 3 * 86400
MAX_BYTES = 64 * 1024 * 1024
MAX_CLIP = 4_400_000
CHUNK = 45_000
BATCH = 8


class CacheHold(RuntimeError):
    pass


class NarrationCache:
    def __init__(self, store, scope, daily_cap=16, clock=time.time):
        if not re.fullmatch(r"[a-z0-9-]{1,100}:[1-8]", scope) or not 1 <= daily_cap <= 24:
            raise CacheHold("invalid narration checkpoint settings")
        self.store, self.scope, self.daily_cap, self.clock = store, scope, daily_cap, clock
        self.owner = secrets.token_hex(16)

    @contextmanager
    def locked(self):
        if not self.store.lease(LEASE, self.owner, self.clock(), 3600):
            raise CacheHold("another private narration job is active")
        try:
            cutoff = int(self.clock()) - TTL
            self.store.db.batch([
                ("DELETE FROM narration_clips WHERE created<=?", cutoff),
                ("DELETE FROM narration_chunks WHERE created<=?", cutoff),
            ])
            yield self
        finally:
            self.store.unlease(LEASE, self.owner)

    def key(self, slot, model, voice, style, text):
        return hashlib.sha256(json.dumps([1,self.scope,slot,model,voice,style,text], ensure_ascii=False).encode()).hexdigest()

    def manifest(self, key):
        rows, _ = self.store.db.run("SELECT digest,size,chunks FROM narration_clips WHERE key=? AND created>?", key, int(self.clock())-TTL)
        return rows[0] if rows else None

    def has(self, key):
        return self.manifest(key) is not None

    def get(self, key):
        m = self.manifest(key)
        if m is None:
            return None
        try:
            size, count = int(m["size"]), int(m["chunks"])
            if not 0 < size <= MAX_CLIP or count != (size+CHUNK-1)//CHUNK:
                raise ValueError()
            data = []
            for start in range(0, count, BATCH):
                rows, _ = self.store.db.run("SELECT idx,data FROM narration_chunks WHERE key=? AND idx>=? AND idx<? ORDER BY idx", key, start, min(start+BATCH,count))
                if [int(r["idx"]) for r in rows] != list(range(start,min(start+BATCH,count))):
                    raise ValueError()
                data.extend(base64.b64decode(r["data"], validate=True) for r in rows)
            raw = b"".join(data)
            if len(raw) != size or hashlib.sha256(raw).hexdigest() != m["digest"]:
                raise ValueError()
            return raw
        except (ValueError, KeyError, TypeError):
            raise CacheHold("private audio checkpoint is corrupt; held for inspection") from None

    def reserve_local(self):
        """Local CPU work has no Gemini quota or provider cooldown."""
        self.ensure_capacity()
        if not self.store.reserve("local-tts", self.clock(), {"calls": 64}, 0, 0, 0):
            raise CacheHold("private daily local speech segment allowance reached")

    def ensure_capacity(self):
        if not self.store.lease(LEASE, self.owner, self.clock(), 3600):
            raise CacheHold("narration lease lost")
        rows, _ = self.store.db.run("SELECT COALESCE(SUM(LENGTH(data)),0) AS used FROM narration_chunks")
        if int(rows[0]["used"]) + MAX_CLIP*2 > MAX_BYTES:
            raise CacheHold("private narration storage cap reached")

    def reserve(self):
        now = self.clock()
        if not self.store.lease(LEASE, self.owner, now, 3600):
            raise CacheHold("narration lease lost")
        cool = self.store.cooling(PROVIDER, now)
        if cool:
            raise CacheHold("Gacrux cooling down", int(cool["until"]))
        rows, _ = self.store.db.run("SELECT COALESCE(SUM(LENGTH(data)),0) AS used FROM narration_chunks")
        if int(rows[0]["used"]) + MAX_CLIP*2 > MAX_BYTES:
            raise CacheHold("private narration storage cap reached")
        if not self.store.reserve(PROVIDER, now, {"calls": self.daily_cap}, 0, 0, 0):
            raise CacheHold("private daily speech request allowance reached", (int(now)//86400+1)*86400)

    def cool(self, seconds, reason):
        until = int(self.clock() + seconds)
        self.store.cool(PROVIDER, until, reason)
        return until

    def save(self, key, raw):
        if not 0 < len(raw) <= MAX_CLIP:
            raise CacheHold("audio checkpoint exceeds size cap")
        if self.has(key):
            return
        now = int(self.clock())
        pieces = [raw[i:i+CHUNK] for i in range(0,len(raw),CHUNK)]
        self.store.db.batch([("DELETE FROM narration_clips WHERE key=?", key), ("DELETE FROM narration_chunks WHERE key=?", key)])
        for start in range(0,len(pieces),BATCH):
            self.store.db.batch([
                ("INSERT INTO narration_chunks(key,idx,data,created) VALUES(?,?,?,?)", key, i,
                 base64.b64encode(pieces[i]).decode(), now)
                for i in range(start,min(start+BATCH,len(pieces)))
            ])
        self.store.db.run("INSERT INTO narration_clips(key,digest,size,chunks,created) VALUES(?,?,?,?,?)",
                          key, hashlib.sha256(raw).hexdigest(), len(raw), len(pieces), now)


def private_cache():
    # Never silently use SQLite on an ephemeral Actions runner.
    if not os.getenv("STUDIO_D1_ID") or not os.getenv("STUDIO_D1_TOKEN"):
        raise CacheHold("private narration storage not configured")
    try:
        daily = int(os.getenv("STUDIO_GACRUX_DAILY_CALLS", "16"))
    except ValueError:
        raise CacheHold("invalid daily narration allowance") from None
    return NarrationCache(connect(), os.environ.get("STUDIO_NARRATION_SCOPE",""), daily)
