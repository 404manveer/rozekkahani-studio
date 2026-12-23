"""Intelligent character selection: reuse / variant / new. Never forces reuse."""
import datetime

# attribute weights for "how well does this asset match the story need"
W = {"category": 40, "age_range": 12, "body_type": 8, "style": 10, "hair": 6, "skin": 6, "clothing": 8, "footwear": 4, "accessories": 3, "distinguishing": 3}
EXACT = 92          # score >= this and every REQUIRED attribute equal -> reuse
VARIANT_MIN = 55    # same category and score >= this -> make a variant of it
RECENT_N = 5


def _norm(v):
    return str(v).strip().lower() if v is not None else None


def _score(asset, need):
    s, miss = 0, []
    attrs = asset.get("attributes", {})
    if _norm(asset["category"]) != _norm(need["category"]):
        return 0, ["category"]
    s += W["category"]
    for k, w in W.items():
        if k == "category" or k not in need:
            continue
        have = asset.get("style") if k == "style" else attrs.get(k)
        if _norm(have) == _norm(need[k]):
            s += w
        else:
            miss.append(k)
    wanted = sum(w for k, w in W.items() if k == "category" or k in need)
    return round(100.0 * s / wanted, 1), miss


def _recent_uses(asset, history_limit=RECENT_N, recent_stories=None):
    recent = recent_stories or []
    return sum(1 for u in asset.get("usage", []) if u["story"] in recent)


def select(reg, need, recent_stories=None, series=False, required=("category",)):
    """need: dict with category (+ optional age_range, body_type, style, hair, skin, clothing, footwear, accessories,
    distinguishing, poses, presets). recent_stories: ids of the last few stories. series: recurring character allowed."""
    cands = [a for a in reg["assets"] if a["kind"] == "character" and a["status"] == "approved"]
    ranked = []
    for a in cands:
        sc, miss = _score(a, need)
        if sc == 0:
            continue
        pose_missing = [p for p in need.get("poses", []) if p not in a.get("poses", [])]
        preset_missing = [p for p in need.get("presets", []) if p not in a.get("compatible_presets", [])]
        recent = _recent_uses(a, recent_stories=recent_stories)
        ranked.append(dict(asset=a, score=sc, missing=miss, pose_missing=pose_missing, preset_missing=preset_missing, recent=recent))
    ranked.sort(key=lambda r: (-r["score"], r["recent"]))
    if not ranked:
        return dict(action="new", asset_id=None, base_id=None, reason="no approved asset in category %r" % need["category"], ranked=[])
    top = ranked[0]
    a = top["asset"]
    exact = top["score"] >= EXACT and not top["missing"]
    if exact and (series or top["recent"] == 0):
        return dict(action="reuse", asset_id=a["id"], base_id=a.get("parent_id") or a["id"], version=a["version"],
                    reason="exact match (score %s)%s" % (top["score"], "; series" if series else ""),
                    needs_pose_generation=top["pose_missing"], needs_preset_validation=top["preset_missing"], ranked=_brief(ranked))
    if exact and top["recent"] > 0:
        # exact but used in a recent story and this is not a series: keep the look varied
        base = a if a["role"] == "base" else _base_of(reg, a)
        return dict(action="variant", asset_id=None, base_id=base["id"], reason="exact match was used recently (%d times); making a distinct variant for variety" % top["recent"],
                    change=sorted(set(need) - {"category", "poses", "presets"}), ranked=_brief(ranked))
    if top["score"] >= VARIANT_MIN:
        base = a if a["role"] == "base" else _base_of(reg, a)
        return dict(action="variant", asset_id=None, base_id=base["id"], reason="same category, partial match (score %s); differs in %s" % (top["score"], ", ".join(top["missing"]) or "-"),
                    change=top["missing"], ranked=_brief(ranked))
    return dict(action="new", asset_id=None, base_id=None, reason="best candidate only %s%% match; story needs a genuinely different character" % top["score"], ranked=_brief(ranked))


def _base_of(reg, a):
    if a["role"] != "variant":
        return a
    return next(x for x in reg["assets"] if x["id"] == a["parent_id"])


def _brief(r):
    return [dict(id=x["asset"]["id"], score=x["score"], missing=x["missing"], recent=x["recent"]) for x in r[:5]]
