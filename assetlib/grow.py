"""Grow the library after a successful cycle. Refuses defective or unverified assets."""
import datetime, os, shutil
from . import registry as R

CATEGORY_CODE = {"boy": "BOY", "girl": "GIRL", "baby": "BABY", "teen": "TEEN", "man": "MAN", "woman": "WOMAN", "grandparent": "GRAND",
                 "teacher": "TEACH", "doctor": "DOC", "farmer": "FARM", "shopkeeper": "SHOP", "dog": "DOG", "cat": "CAT", "rabbit": "RABBIT",
                 "bird": "BIRD", "elephant": "ELEPH", "fantasy": "FANT"}


def next_id(reg, category, role, kind="character"):
    code = CATEGORY_CODE.get(category, category.upper().replace("-", "_")[:8])
    tag = {"base": "BASE", "variant": "VAR", "standalone": "ASSET"}[role]
    prefix = "%s_%s_" % (code, tag) if kind == "character" else "%s_%s_" % (kind.upper(), code)
    n = 1 + max([int(a["id"].rsplit("_", 1)[1]) for a in reg["assets"] if a["id"].startswith(prefix) and a["id"].rsplit("_", 1)[1].isdigit()] + [0])
    return "%s%03d" % (prefix, n)


def compress_to_webp(src, dst, max_side=1024, quality=84):
    from PIL import Image
    im = Image.open(src)
    im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") and "transparency" in im.info or im.mode == "RGBA" else "RGB")
    im.thumbnail((max_side, max_side))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    im.save(dst, "WEBP", quality=quality, method=6)   # no optimize flag needed; WebP keeps transparency
    return dst


def add_asset(reg, meta, images, checks, root=R.ROOT, today=None, candidate=False):
    """meta: kind, category, role, parent_id, description, style, attributes, poses, compatible_presets, rig_config, license.
    images: {view: path}. checks: [{name,result,evidence}]. Returns (status, id_or_reason)."""
    res = {c["name"]: c["result"] for c in checks}
    bad = [m for m in R.MANDATORY_CHECKS if res.get(m) != "PASS"]
    waiting = bool(bad) and candidate and not any(c["result"] == "FAIL" for c in checks)      # nobody could check it yet: kept, but never used until it passes
    if bad and not waiting:
        return "rejected", "not saved: mandatory checks not PASS: " + ", ".join("%s=%s" % (m, res.get(m, "missing")) for m in bad)
    refs, tmp = [], []
    for view, p in images.items():
        h = R.sha256_file(p)
        for a in reg["assets"]:
            if any(r["sha256"] == h for r in a.get("references", [])):
                return "duplicate", a["id"]
    aid = next_id(reg, meta["category"], meta["role"], meta.get("kind", "character"))
    ver = 1
    for view, p in images.items():
        rel = "library/assets/%s/v%d/%s.webp" % (aid, ver, view)
        dst = os.path.join(root, rel)
        compress_to_webp(p, dst)
        refs.append(dict(view=view, path=rel, sha256=R.sha256_file(dst), bytes=os.path.getsize(dst)))
    for r in refs:  # dedupe again after compression
        for a in reg["assets"]:
            if any(x["sha256"] == r["sha256"] for x in a.get("references", [])):
                shutil.rmtree(os.path.join(root, "library/assets", aid), ignore_errors=True)
                return "duplicate", a["id"]
    a = dict(id=aid, kind=meta.get("kind", "character"), category=meta["category"], role=meta["role"], parent_id=meta.get("parent_id"),
             version=ver, created=today or datetime.date.today().isoformat(), description=meta["description"], style=meta["style"],
             attributes=meta.get("attributes", {}), references=refs, poses=meta.get("poses", []), layers=meta.get("layers", []),
             compatible_presets=meta.get("compatible_presets", []), rig_config=meta.get("rig_config"), status="candidate" if waiting else "approved",
             quality=dict(checks=checks), license=meta["license"], usage=[])
    reg["assets"].append(a)
    f = R.validate(reg, root=root)
    if not R.ok(f):
        reg["assets"].remove(a)
        shutil.rmtree(os.path.join(root, "library/assets", aid), ignore_errors=True)
        return "rejected", "; ".join(m for l, _, m in f if l == "FAIL")[:300]
    return "waiting" if waiting else "added", aid


def settle(reg, aid, checks, root=R.ROOT):
    """A waiting picture was checked: PASS -> approved, FAIL -> deleted, no answer -> keeps waiting."""
    a = next(x for x in reg["assets"] if x["id"] == aid); r = [c["result"] for c in checks]
    if all(x == "PASS" for x in r): a["status"] = "approved"; a["quality"] = dict(checks=checks); return "approved"
    if "FAIL" in r: reg["assets"].remove(a); shutil.rmtree(os.path.join(root, "library/assets", aid), ignore_errors=True); return "deleted"
    return "waiting"


def record_usage(reg, asset_ids, story, video, today=None):
    by = {a["id"]: a for a in reg["assets"]}
    for i in asset_ids:
        a = by[i]
        a.setdefault("usage", []).append(dict(date=today or datetime.date.today().isoformat(), story=story, video=video, asset_version=a["version"]))
    return reg
