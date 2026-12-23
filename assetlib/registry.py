"""Machine-readable asset registry: load, save, and EXECUTABLE validation.
Nothing is 'approved' unless the checks below pass (never because Gemini made it)."""
import hashlib, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "library")
REG = os.path.join(LIB, "registry.json")
SCHEMA = os.path.join(LIB, "schemas", "asset.schema.json")
PRESETS = os.path.join(ROOT, "skills", "video-director", "presets", "animation-registry.json")

MAX_FILE_BYTES = 400_000        # one reference image (WebP) must stay small
TOTAL_BUDGET_BYTES = 150_000_000  # plain-Git budget; beyond this, plan Git LFS (see rules/asset-storage.md)
MANDATORY_CHECKS = ("identity", "opacity", "style")  # must be PASS for approval


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load(path=REG):
    if not os.path.exists(path):
        return {"schema_version": 1, "assets": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(reg, path=REG):
    reg["assets"].sort(key=lambda a: a["id"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)
        f.write("\n")


def preset_names():
    try:
        with open(PRESETS, encoding="utf-8") as f:
            d = json.load(f)
        p = d.get("presets", d)
        return set(p.keys()) if isinstance(p, dict) else {x["name"] for x in p}
    except Exception:
        return set()


def validate(reg, root=ROOT, check_files=True):
    """Return list of (level, asset_id, message). Level FAIL blocks; WARN informs."""
    out = []
    try:
        import jsonschema
        with open(SCHEMA, encoding="utf-8") as f:
            schema = json.load(f)
        for e in jsonschema.Draft202012Validator(schema).iter_errors(reg):
            out.append(("FAIL", "-", "schema: " + e.message[:160] + " at " + "/".join(map(str, e.path))))
        if out:
            return out
    except ImportError:
        out.append(("WARN", "-", "jsonschema not installed: schema not checked"))
    assets = reg.get("assets", [])
    by_id, seen_hash, total = {}, {}, 0
    presets = preset_names()
    for a in assets:
        i = a["id"]
        if i in by_id:
            out.append(("FAIL", i, "duplicate id"))
        by_id[i] = a
    for a in assets:
        i = a["id"]
        par = a.get("parent_id")
        if a["role"] == "variant":
            if not par or par not in by_id:
                out.append(("FAIL", i, "variant has missing parent_id %r" % par))
            else:
                p = by_id[par]
                if p["role"] != "base":
                    out.append(("FAIL", i, "parent %s is not a base character" % par))
                if p["category"] != a["category"] and a["kind"] == "character":
                    out.append(("WARN", i, "variant category differs from parent"))
                if par == i:
                    out.append(("FAIL", i, "variant is its own parent"))
        elif par:
            out.append(("FAIL", i, "only variants may have parent_id"))
        for p in a.get("compatible_presets", []):
            if presets and p not in presets:
                out.append(("FAIL", i, "unknown animation preset %r" % p))
        refs = a.get("references", [])
        for r in refs:
            total += r["bytes"]
            if r["bytes"] > MAX_FILE_BYTES:
                out.append(("FAIL", i, "reference %s is %d bytes (> %d): compress it" % (r["path"], r["bytes"], MAX_FILE_BYTES)))
            if r["sha256"] in seen_hash and seen_hash[r["sha256"]] != i:
                out.append(("FAIL", i, "duplicate image of %s (same sha256): reuse that asset" % seen_hash[r["sha256"]]))
            seen_hash[r["sha256"]] = i
            if check_files:
                fp = os.path.join(root, r["path"])
                if not os.path.exists(fp):
                    out.append(("FAIL", i, "missing file " + r["path"]))
                elif sha256_file(fp) != r["sha256"]:
                    out.append(("FAIL", i, "file changed (sha256 mismatch): " + r["path"]))
        if a.get("rig_config") and check_files and not os.path.exists(os.path.join(root, a["rig_config"])):
            out.append(("FAIL", i, "missing rig_config " + a["rig_config"]))
        if a["status"] == "approved":
            if not refs:
                out.append(("FAIL", i, "approved but has no reference image"))
            res = {c["name"]: c["result"] for c in a.get("quality", {}).get("checks", [])}
            for m in MANDATORY_CHECKS:
                if res.get(m) != "PASS":
                    out.append(("FAIL", i, "approved but check %r is %s (needs PASS)" % (m, res.get(m, "missing"))))
            if not a["license"].get("commercial_use"):
                out.append(("FAIL", i, "approved but commercial use not confirmed"))
            if a["kind"] == "character" and a["category"] in ("dog", "cat", "rabbit", "bird", "elephant") and not a.get("rig_config"):
                out.append(("WARN", i, "animal without rig_config: animation will use heuristic rig"))
    if total > TOTAL_BUDGET_BYTES:
        out.append(("FAIL", "-", "library is %.0f MB, over the %.0f MB plain-Git budget: move to Git LFS" % (total / 1e6, TOTAL_BUDGET_BYTES / 1e6)))
    return out


def ok(findings):
    return not any(l == "FAIL" for l, _, _ in findings)
