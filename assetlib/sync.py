"""python -m assetlib.sync pull | push | check : the saved characters live in the private database, never in the repository.
pull fills library/ from the database, push saves library/ back, check proves that every saved character is reused.
STUDIO_D1_ID set = the Cloudflare database. LIBRARY_DB = a local file, for tests only."""
import base64, hashlib, json, os, sys, time
from . import registry as R

TABLE = "CREATE TABLE IF NOT EXISTS library_files (path TEXT PRIMARY KEY, sha TEXT NOT NULL, body TEXT NOT NULL, updated INTEGER NOT NULL)"
REGISTRY = "library/registry.json"


class Refused(Exception):
    pass


def connect():
    from mystery.studio_store import CloudflareD1, SQLite
    if os.getenv("STUDIO_D1_ID"):
        db = CloudflareD1(os.getenv("CF_ACCOUNT_ID", ""), os.environ["STUDIO_D1_ID"], os.getenv("STUDIO_D1_TOKEN", ""))
    elif os.getenv("LIBRARY_DB"):
        db = SQLite(os.environ["LIBRARY_DB"])
    else:
        raise Refused("no database is set: STUDIO_D1_ID is empty")
    db.run(TABLE)
    return db


def allowed(path):
    return path == REGISTRY or (path.startswith("library/assets/") and ".." not in path.split("/") and "\\" not in path)


def local_files(root):
    found = [REGISTRY] if os.path.isfile(os.path.join(root, REGISTRY)) else []
    for top, _, names in os.walk(os.path.join(root, "library", "assets")):
        found += [os.path.relpath(os.path.join(top, n), root).replace(os.sep, "/") for n in names]
    return sorted(found)


def approved(text):
    return {a["id"] for a in json.loads(text)["assets"] if a["status"] == "approved"}


def pull(db, root=R.ROOT):
    rows = db.run("SELECT path, sha, body FROM library_files")[0]
    got = {}
    for row in rows:                                  # check everything before writing anything
        data = base64.b64decode(row["body"])
        if not allowed(row["path"]) or hashlib.sha256(data).hexdigest() != row["sha"]:
            raise Refused("damaged or unexpected entry in the database: " + row["path"])
        got[row["path"]] = data
    for path, data in got.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(data)
    return len(got)


def push(db, root=R.ROOT, now=None):
    paths = local_files(root)
    if REGISTRY not in paths:
        raise Refused("there is no registry to save")
    reg = R.load(os.path.join(root, REGISTRY))
    if not R.ok(R.validate(reg, root)):
        raise Refused("the library did not pass its checks")
    old = db.run("SELECT body FROM library_files WHERE path=?", REGISTRY)[0]
    if old:
        lost = approved(base64.b64decode(old[0]["body"])) - {a["id"] for a in reg["assets"] if a["status"] == "approved"}
        if lost:
            raise Refused("this would lose saved characters: " + ", ".join(sorted(lost)))
    rows = []
    for path in paths:
        with open(os.path.join(root, path), "rb") as f:
            data = f.read()
        rows.append(("INSERT OR REPLACE INTO library_files (path,sha,body,updated) VALUES (?,?,?,?)",
                     path, hashlib.sha256(data).hexdigest(), base64.b64encode(data).decode(), int(now or time.time())))
    for row in db.run("SELECT path FROM library_files")[0]:
        if row["path"] not in paths:
            rows.append(("DELETE FROM library_files WHERE path=?", row["path"]))
    db.batch(rows)
    return len(paths)


def check(root=R.ROOT):
    "Ask the casting rule for each saved character by its own description. It must pick that character, not draw a new one."
    from . import cast as C
    reg = R.load(os.path.join(root, REGISTRY))
    bad = []
    for a in sorted((a for a in reg["assets"] if a["status"] == "approved"), key=lambda a: a["id"]):
        need = C.need_of(a["description"])
        got, change = C.choose(reg, need, a["style"], "", set()) if need else (None, None)
        ok = bool(got) and got["id"] == a["id"] and not change
        print(a["id"], "reused" if ok else "NOT reused")
        bad += [] if ok else [a["id"]]
    return bad


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    try:
        if cmd == "pull":
            n = pull(connect())
            print("library loaded from the database: %d files" % n if n else "no saved library yet")
        elif cmd == "push":
            print("library saved to the database: %d files" % push(connect()))
        elif cmd == "check":
            return 1 if check() else 0
        else:
            print(__doc__)
            return 2
    except Refused as exc:
        print("FAIL:", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
