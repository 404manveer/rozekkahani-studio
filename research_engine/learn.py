"""What our own numbers and the owner's ratings say about techniques. Careful words: a few reels never prove a cause."""
from statistics import median


PLATFORMS = ("facebook", "instagram", "youtube")
MAIN = ("retention_10s", "avg_percent", "completion", "retention_3s")


def items(store):
    """Newest value of each metric per item and platform, with the techniques of exactly THAT episode.
    known=False: nobody checked which techniques the episode has. Such an item is never counted as 'without'."""
    rows, _ = store.run("SELECT item,platform,metric,day,value,story_id,part FROM research_results ORDER BY day")
    story_uses, episodes, used = {}, {}, {}
    for u in store.run("SELECT technique_id,story_id FROM research_uses")[0]:
        story_uses.setdefault(u["story_id"], set()).add(u["technique_id"])
    for e in store.run("SELECT * FROM research_episodes")[0]:
        episodes[e["story_id"], int(e["part"])] = e
    for u in store.run("SELECT story_id,part,technique_id FROM research_episode_uses WHERE state='used'")[0]:
        used.setdefault((u["story_id"], int(u["part"])), set()).add(u["technique_id"])
    split = {k[0] for k in episodes}
    out = []
    for r in {(r["item"], r["platform"], r["metric"]): r for r in rows}.values():
        story, part = r["story_id"], int(r["part"])
        if story in split:
            e = episodes.get((story, part or 1)) if part or (story, 2) not in episodes else None      # a number without its episode says nothing about one episode
            out.append(dict(r, value=float(r["value"]), part=part, known=bool(e and int(e["checked"])), used=used.get((story, part or 1), set()) if e else set(), about=e or {}))
        else:                                              # recorded for the whole story only
            out.append(dict(r, value=float(r["value"]), part=part, known=story in story_uses, used=story_uses.get(story, set()), about={}))
    return out


def per_story(rows):
    "several reels of one story are ONE observation: they share the plot, the voice and the week"
    groups = {}
    for r in rows:
        groups.setdefault(r["story_id"] or r["item"], []).append(r["value"])
    return [median(v) for v in groups.values()]


def compare(yes, no):
    a, b = median(yes), median(no)
    wins = sum((x > y) + .5 * (x == y) for x in yes for y in no) / (len(yes) * len(no))
    return dict(lift=round((a - b) / max(b, 1e-9), 3), wins=round(wins, 2), n=(len(yes), len(no)), a=a, b=b)


def associations(store, metric_order=MAIN, genre=None):
    """One result per technique, metric AND platform, never mixed: every platform counts a play in its own way.
    Needs at least proven_items different stories on BOTH sides. verdict: better | worse | mixed | unclear"""
    from .store import CONFIG
    need, sure, out = CONFIG["evidence"]["proven_items"], CONFIG["evidence"]["wins"], {}
    rows = [r for r in items(store) if r["known"] and (genre is None or r["about"].get("genre") == genre)]
    names = {t["id"]: t["name"] for t in store.techniques()} if rows else {}
    for metric in metric_order:
        for platform in PLATFORMS:
            group = [r for r in rows if r["metric"] == metric and r["platform"] == platform]
            for tid in sorted(set().union(*(r["used"] for r in group)) if group else ()):
                yes, no = per_story([r for r in group if tid in r["used"]]), per_story([r for r in group if tid not in r["used"]])
                if len(yes) >= need and len(no) >= need:
                    out.setdefault(tid, []).append(dict(compare(yes, no), metric=metric, platform=platform))
    for tid, found in out.items():
        up, down = [f for f in found if f["lift"] >= .1 and f["wins"] >= sure], [f for f in found if f["lift"] <= -.1 and f["wins"] <= 1 - sure]
        against = [f for f in found if (f["lift"] < 0 if up else f["lift"] > 0)]
        verdict = "mixed" if (up and down) or ((up or down) and against) else "better" if up else "worse" if down else "unclear"
        first = (up or down or found)[0]
        words = "; ".join(f"{f['metric']} on {f['platform']}: middle value {f['a']:g} with it ({f['n'][0]} stories), {f['b']:g} without ({f['n'][1]}), higher in {round(f['wins'] * 100)}% of the comparisons" for f in found)
        out[tid] = dict(id=tid, name=names.get(tid, tid), verdict=verdict, rows=found, metric=first["metric"], platform=first["platform"], n=first["n"],
                        lift=first["lift"] if verdict in ("better", "worse") else 0,
                        words=words + (". The platforms or measures disagree, so nothing follows from it" if verdict == "mixed" else ". Too small or too uncertain" if verdict == "unclear" else ". An association, not a proven cause"))
    return out


def breakdown(store, metric="retention_10s", least=3):
    "facts, no conclusions: middle values by genre, form, place in the story, length and opening. -> [(platform, what, value, middle, stories)]"
    out, rows = [], [r for r in items(store) if r["metric"] == metric and r["about"]]
    place = lambda e: "only episode" if int(e["parts"]) == 1 else "first episode" if int(e["part"]) == 1 else "last episode" if e["part"] == e["parts"] else "middle episode"
    length = lambda e: "" if not float(e["seconds"]) else "under 50 s" if float(e["seconds"]) < 50 else "50 to 65 s" if float(e["seconds"]) <= 65 else "over 65 s"
    for platform in PLATFORMS:
        for what, of in (("genre", lambda e: e["genre"]), ("form", lambda e: e["format"]), ("place", place), ("length", length), ("opening", lambda e: e["hook_type"])):
            groups = {}
            for r in rows:
                if r["platform"] == platform and of(r["about"]):
                    groups.setdefault(of(r["about"]), []).append(r)
            for name, group in sorted(groups.items()):
                values = per_story(group)
                if len(values) >= least:
                    out.append((platform, what, name, median(values), len(values)))
    return out


def proposals(store):
    "-> [(technique, old status, new status, reason)]. Popular foreign reels can never make a technique 'proven'"
    from .store import CONFIG
    e, taste, found, out = CONFIG["evidence"], store.taste(), associations(store), []
    for t in store.techniques():
        if t["status"] == "retired":
            continue
        new, why, f = None, "", found.get(t["id"])
        if f and f["verdict"] == "better":
            new, why = "proven", f["words"]
        elif f and f["verdict"] == "worse":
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



