"""Daily, weekly and monthly reports. Built by counting what is really in the database; too little data is said openly."""
from collections import Counter
from datetime import date, timedelta
import json

from .learn import associations, breakdown, proposals
from .store import CONFIG, day
from .text import words

START = 19800                                              # a day begins at midnight in India


def span(kind, on):
    d = date.fromisoformat(on)
    first = {"daily": d, "weekly": d - timedelta(days=6), "monthly": d.replace(day=1)}[kind]
    seconds = lambda x: (x - date(1970, 1, 1)).days * 86400 - START
    return first, seconds(first), seconds(d + timedelta(days=1))


def build(store, kind="daily", on=None, save=True):
    "-> (markdown, enough data?)"
    on = on or day(store.now())
    first, a, b = span(kind, on)
    refs = [store.details(r["id"]) for r in store.run("SELECT id FROM research_refs WHERE updated>=? AND updated<? ORDER BY updated LIMIT 200", a, b)[0]]
    studied = [r for r in refs if r["status"] in ("analysed", "approved")]
    names = {t["id"]: t for t in store.techniques()}
    shown = Counter(x["technique_id"] for r in studied for x in r["ref_techniques"])
    interest = {r["id"]: float(f["score"]) for r in refs for f in r["feedback"] if f["name"] == "interest"}
    said = [(r["id"], f["name"], f["text"]) for r in refs for f in r["feedback"] if f["text"]]
    enough = len(studied) >= CONFIG["report_min"][kind]
    title = {"daily": f"Research of {on}", "weekly": f"Research week {first} to {on}", "monthly": f"Research month {on[:7]}"}[kind]
    L = [f"# {title}", "", "Observed = in the database. Idea = not tested yet.", ""]
    if not enough:
        L += [f"**Not enough research for conclusions:** {len(studied)} studied reference(s); this report needs {CONFIG['report_min'][kind]}. Below are only the facts.", ""]
    L += ["## References", ""] + ([f"- `{r['id']}` {r['platform']} · {r['genre'] or 'genre open'} · {r['status']} · access {r['access']} · confidence {r['confidence']}" + (f" · your interest {interest[r['id']]:g}/10" if r["id"] in interest else "") + (f" · {r['url']}" if r["url"] else f" · {r['ref_key']}") for r in refs] or ["- none"])
    blocked = [r for r in refs if r["access"] == "none" and r["status"] in ("blocked", "submitted")]
    if blocked:
        L += ["", f"Not studied yet or not accessible: {len(blocked)}. A screen recording, screenshots or a transcript would help."]
    if shown:
        L += ["", "## Techniques observed", ""] + [f"- {names[t]['name']} ({t}): in {n} reference(s), status {names[t]['status']}" for t, n in shown.most_common(8)]
    hooks = [(interest.get(r["id"], -1), r) for r in studied if r["data"].get("structure", {}).get("hook_mechanism")]
    if hooks:
        L += ["", "## Most interesting openings", ""] + [f"- {r['data']['structure']['hook_mechanism']} (`{r['id']}`" + (f", {s:g}/10)" if s >= 0 else ", not rated)") for s, r in sorted(hooks, key=lambda x: -x[0])[:5]]
    if said:
        L += ["", "## In your words", ""] + [f"- {name.replace('_', ' ')} (`{rid}`): {text}" for rid, name, text in said[:12]]
    weak = [(r["id"], x) for r in studied for x in r["data"].get("structure", {}).get("boring_parts", [])]
    drops = [(r["id"], t) for r in studied for t in r["timeline"] if int(t["curiosity"]) < 0]
    if weak or drops:
        L += ["", "## Where interest fell", ""] + [f"- `{i}`: {x}" for i, x in weak[:6]] + [f"- `{i}` {float(t['start_s']):g} to {float(t['end_s']):g} s: {json.loads(t['data'])['event']}" for i, t in drops[:6]]
    if kind != "daily":
        themes = Counter(w for r in studied for w in set(words(r["data"].get("structure", {}).get("premise", ""))))
        L += ["", "## Themes seen more than once", ""] + ([f"- {w}: {n}" for w, n in themes.most_common(8) if n > 1] or ["- none"])
        best = sorted(((a_, n, t) for t, (a_, n) in store.taste().items()), reverse=True)[:5]
        L += ["", "## Techniques you rated best", ""] + ([f"- {names[t]['name']}: {a_:.1f}/10 from {n} reference(s)" for a_, n, t in best] or ["- no ratings yet"])
        worn = [t for t in names.values() if t["last_used"] >= store.now() - CONFIG["repeat_days"] * 86400 and t["uses"] >= 2]
        L += ["", "## Used often in our own stories, better pause", ""] + ([f"- {t['name']}: {t['uses']} stories" for t in worn[:8]] or ["- nothing"])
        found = associations(store)
        L += ["", "## Our own numbers", ""] + ([f"- {f['name']}: {f['words']}" for f in found.values()] or ["- not enough of our own numbers yet (5 stories with and 5 without a technique, same platform, same measure)"])
        groups = breakdown(store)
        L += ["", "## Ten-second retention by kind of episode (facts, no conclusion)", ""] + ([f"- {p}, {what} {name}: middle value {v:g}% from {n} stories" for p, what, name, v, n in groups] or ["- fewer than 3 stories in every group"])
    ours = {x["technique_id"] for r in studied if r["platform"] == "own" for x in r["ref_techniques"]}
    ideas = [f"Idea: {names[t]['name']} is not recorded in our own stories yet. Try it in one opening and compare the first ten seconds." for t, _ in shown.most_common() if not names[t]["uses"] and t not in ours][:3]
    L += ["", "## Next experiments", ""] + ([f"- {x}" for x in ideas] or ["- no new idea from this period"])
    if kind == "monthly":
        n, pages = store.counts(), store.run("SELECT COUNT(*) AS n FROM research_concepts WHERE status='chosen'")[0][0]["n"]
        used = store.run("SELECT name FROM sqlite_master WHERE type='table' AND name='usage'")[0]
        ai = store.run("SELECT provider,SUM(calls) AS c FROM usage WHERE day>=? GROUP BY provider", first.isoformat())[0] if used else []
        L += ["", "## Library and database", "", f"- {n['refs']} references, {n['techniques']} techniques, {n['observations']} observations, {n['feedback']} ratings, {pages} chosen story concepts",
              f"- about {sum(n.values())} rows in total", "- AI calls: " + (", ".join(f"{r['provider']} {r['c']}" for r in ai) or "not recorded here"),
              "- Vector search: " + ("worth a look, more than 2,000 references" if n["refs"] > 2000 else "not needed yet; think again when searches miss references you know are there, or above 2,000 references")]
        L += ["", "## Proposed status changes (you decide)", ""] + ([f"- {names[t]['name']}: {o} → {w}. {why}" for t, o, w, why in proposals(store)] or ["- none"])
    text = "\n".join(L) + "\n"
    if save:
        store.run("INSERT INTO research_reports (kind,period,markdown,enough,at) VALUES (?,?,?,?,?) ON CONFLICT(kind,period) DO UPDATE SET markdown=excluded.markdown,enough=excluded.enough,at=excluded.at", kind, on[:7] if kind == "monthly" else on, text, int(enough), store.now())
    return text, enough
