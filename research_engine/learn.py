"""What our own numbers and the owner's ratings say about techniques. Careful words: a few reels never prove a cause."""
from statistics import median


def items(store):
    "newest value of each metric per item and platform, joined with the techniques of its story"
    rows, _ = store.run("SELECT item,platform,metric,day,value,story_id FROM research_results ORDER BY day")
    uses = {}
    for u in store.run("SELECT technique_id,story_id FROM research_uses")[0]:
        uses.setdefault(u["story_id"], set()).add(u["technique_id"])
    last = {(r["item"], r["platform"], r["metric"]): r for r in rows}
    return [dict(r, value=float(r["value"]), used=uses.get(r["story_id"], set())) for r in last.values()]


def associations(store, metric_order=("retention_10s", "avg_percent", "completion", "retention_3s")):
    """Compares only the same metric on the same platform. Needs at least proven_items items on BOTH sides."""
    from .store import CONFIG
    need, out = CONFIG["evidence"]["proven_items"], {}
    rows = items(store)
    names = {t["id"]: t["name"] for t in store.techniques()} if rows else {}
    for metric in metric_order:
        for platform in ("facebook", "instagram", "youtube"):
            group = [r for r in rows if r["metric"] == metric and r["platform"] == platform]
            for tid in set().union(*(r["used"] for r in group)) if group else ():
                yes, no = [r["value"] for r in group if tid in r["used"]], [r["value"] for r in group if tid not in r["used"]]
                if tid in out or len(yes) < need or len(no) < need:
                    continue
                a, b = median(yes), median(no)
                lift = (a - b) / max(b, 1e-9)
                out[tid] = dict(id=tid, name=names.get(tid, tid), metric=metric, platform=platform, n=(len(yes), len(no)), lift=round(lift, 3),
                                words=f"{metric} on {platform}: middle value {a:g} with it ({len(yes)} items), {b:g} without ({len(no)} items). An association, not a proven cause")
    return out


def proposals(store):
    "-> [(technique, old status, new status, reason)]. Popular foreign reels can never make a technique 'proven'"
    from .store import CONFIG
    e, taste, found, out = CONFIG["evidence"], store.taste(), associations(store), []
    for t in store.techniques():
        if t["status"] == "retired":
            continue
        new, why, f = None, "", found.get(t["id"])
        if f and f["lift"] >= .1:
            new, why = "proven", f["words"]
        elif f and f["lift"] <= -.1:
            new, why = "underperforming", f["words"]
        elif t["refs"] >= e["promising_refs"] and taste.get(t["id"], (0, 0))[0] >= e["promising_score"] and taste[t["id"]][1] >= e["promising_refs"]:
            new, why = "promising", f"owner interest {taste[t['id']][0]:.1f}/10 over {taste[t['id']][1]} references"
        elif t["refs"] >= e["observed_refs"] and t["status"] == "experimental":
            new, why = "observed", f"seen in {t['refs']} approved reference(s)"
        if new and new != t["status"]:
            out.append((t["id"], t["status"], new, why))
    return out


def apply(store, rows):
    for tid, old, new, _ in rows:
        store.run("UPDATE research_techniques SET status=?,updated=? WHERE id=? AND status=?", new, store.now(), tid, old)
    return len(rows)


