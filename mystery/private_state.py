"""Migration of the legacy evening index into the existing private store.
The live workflow never falls back to Git after switching. Import is insert-only;
writers must present the version read and may not overwrite a newer index.
"""
import json
import time

from .studio_store import Changed, scrub

KEY = "legacy_evening_state_v1"


def validate(state):
    if not isinstance(state, dict):
        raise ValueError("state is not an object")
    for key, kind in (("queue", list), ("told", list), ("ready", dict), ("history", list), ("posted", list)):
        if not isinstance(state.get(key), kind):
            raise ValueError("missing or malformed state field")
    if type(state.get("part")) is not int or state["part"] < 1:
        raise ValueError("invalid part")
    for key in ("plan", "next_plan"):
        if state.get(key) is not None and not isinstance(state[key], dict):
            raise ValueError("malformed plan")


def encode(state, version):
    validate(state)
    return scrub(json.dumps({"version": version, "state": state}, ensure_ascii=False, sort_keys=True))


def initialize(store, state, now=None):
    _, changed = store.db.run("INSERT OR IGNORE INTO meta(key,value,at) VALUES(?,?,?)", KEY, encode(state, 1), int(time.time() if now is None else now))
    return changed == 1


def read(store):
    raw = store.get(KEY)
    if raw is None:
        raise Changed("private evening index has not been imported")
    data = json.loads(raw)
    validate(data["state"])
    return data["version"], data["state"]


def save(store, expected_version, state, now=None):
    old, before = read(store)
    if old != expected_version:
        raise Changed("private evening index changed")
    _, changed = store.db.run("UPDATE meta SET value=?,at=? WHERE key=? AND value=?", encode(state, old + 1),
                              int(time.time() if now is None else now), KEY, encode(before, old))
    if changed != 1:
        raise Changed("private evening index changed")
    return old + 1
