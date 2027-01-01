"""Readable report of one story. Private: goes to the archive and to the owner's Telegram chat, never to the repository."""
import difflib
import json
from datetime import datetime, timedelta, timezone

from . import studio_rules as R
from .studio_store import scrub

NAMES = {"gemini": "Gemini", "groq": "Groq", "cloudflare": "Cloudflare", "claude": "Claude", "owner": "Owner", "code": "Code check", "planner": "Episode planner"}
STATUS = {"working": "In progress", "paused": "Paused; saved for retry", "held": "Waits for you", "rejected": "Not good enough after the allowed rewrites",
          "ready": "Approved, in the reserve", "published": "Published", "withdrawn": "Dropped by you", "cleaned": "Old texts removed"}


def status_line(s):
    if s["status"] == "working" and s["stage"] == "review" and s["revision"]:
        return "Awaiting final review"
    status = STATUS.get(s["status"], s["status"])
    if s["status"] == "paused" and s.get("next_try"):
        status += " (eligible after " + datetime.fromtimestamp(s["next_try"], timezone(timedelta(hours=5, minutes=30))).strftime("%d %b %I:%M %p IST") + ")"
    return status + (f" ({s['reason']})" if s.get("reason") else "")


def reviewed_drafts(s):
    "the texts that really went to a reviewer, in order, plus the newest one"
    wanted = sorted({r["draft"] for r in s["reviews"]} | ({len(s["drafts"]) - 1} if s["drafts"] else set()))
    return [(n, s["drafts"][n]) for n in wanted]


def compare(old, new):
    "what the rewrite really did, sentence by sentence"
    a, b = R.sentences(old["story"]), R.sentences(new["story"])
    gone, fresh = [], []
    for tag, i, j, k, l in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag != "equal":
            gone += a[i:j]
            fresh += b[k:l]
    return dict(kept=len(a) - len(gone), removed=gone, added=fresh, words=(len(R.words(old["story"])), len(R.words(new["story"]))), opening=(a[0] if a else "", b[0] if b else ""))


def structured(s):
    "everything worth keeping, as plain data"
    out = {k: s.get(k) for k in ("id", "genre", "status", "stage", "title", "concept", "secret", "cast", "revision", "score", "threshold", "reason", "created", "finished",
                                 "seconds", "drafts", "reviews", "issues", "fallbacks", "plan", "parts", "scripts", "split_by", "faith_by", "owner_ok", "notes", "research", "form", "build", "refusals", "faith_open", "techniques_used", "spent", "repair_history", "repair_counts")}
    pairs = reviewed_drafts(s)
    out["comparisons"] = [dict(compare(a, b), from_draft=n, to_draft=m) for (n, a), (m, b) in zip(pairs, pairs[1:])]
    calls = [d["writer"] for d in s["drafts"]] + s["reviews"] + [x["writer"] for x in s["scripts"]]
    out["tokens_reported"] = dict(tokens_in=sum(c.get("tokens_in") or 0 for c in calls), tokens_out=sum(c.get("tokens_out") or 0 for c in calls))
    return json.loads(scrub(json.dumps(out, ensure_ascii=False)))


def summary(s):
    "the short Telegram message"
    heading = "☀️ Morning Story Review" if R.TYPES.get(s["genre"], {}).get("slot") == "morning" else "🌙 Evening Story Review"
    lines = [heading, "", f"Title: {s['title'] or '(not written yet)'}", f"Genre: {s['genre'].title()}"]
    if s["drafts"]:
        lines.append("Writer: " + NAMES[s["drafts"][-1]["writer"]["provider"]])
    latest = {}
    for r in s["reviews"]:
        latest[r["provider"]] = r
    for name in ("claude", "groq", "cloudflare"):
        if name in latest:
            r = latest[name]
            shown = f"{r['total']:g}/100" if r["scores"] else "no readable score"
            lines.append(f"{NAMES[name]}: {shown}" + ("" if r["draft"] == len(s["drafts"]) - 1 else f" (for revision {r['revision']})"))
    lines.append(f"Revision: {s['revision']}/{R.RULES['max_revisions'] + s.get('extra', 0)}")
    solved = [i for i in s["issues"] if i["state"] == "resolved"]
    waiting = [i for i in s["issues"] if i["state"] == "open"]
    if s.get("split_attempts"):
        last=s["split_attempts"][-1]
        lines.append("Episode planning: "+("passed" if not last["errors"] else "held — see private report"))
    if s.get("plan"):
        p = s["plan"]
        lines.append(f"Episodes: {p['episode_count']} (" + ", ".join(f"about {e['estimated_duration_seconds']} s" for e in p["episodes"]) + ")")
    if s.get("repair_counts"):
        lines.append("Scoped repairs: " + ", ".join(f"{k} {v}" for k,v in s["repair_counts"].items()))
    if solved:
        lines += ["", "Solved:"] + [f"• {i['problem'][:110]}" for i in solved[:5]]
    if waiting:
        lines += ["", "Still open:"] + [f"• [{i['severity']}] {i.get('code', '')} {i['problem'][:160]}" + (f" (location: {i['location'][:100]})" if i.get("location") else "") for i in waiting[:5]]
    return scrub("\n".join(lines + ["", "Status: " + status_line(s), f"ID: {s['id']}"]))[:3900]


def markdown(s):
    d, L = structured(s), []
    add = L.append
    add(f"# {s['title'] or 'Untitled'}\n\n**Private. Not published.** ID `{s['id']}` · {s['genre'].title()} · {status_line(s)}\n")
    add(f"- Idea: {s['concept']}\n- Hidden truth: {s['secret']}\n- Rewrites after the first review: {s['revision']}\n- Work time: {round(s['seconds'] / 60, 1)} min · "
        f"tokens reported by the providers: {d['tokens_reported']['tokens_in']} in, {d['tokens_reported']['tokens_out']} out")
    if s.get("drafts"):
        m = R.readability_metrics(s["drafts"][-1]["story"])
        add(f"- Narration length (advisory only, never a repair trigger): longest {m['longest']} words; average {m['average']}.")
    if s.get("owner_ok"):
        add("- Approved by the owner")
    if s.get("form"):
        add("- Way of telling: " + s["form"].replace("_", " "))
    if s.get("build"):
        add("- Structure: " + ", ".join(f"{k.replace('_', ' ')} = {v.replace('_', ' ')}" for k, v in s["build"].items()))
    if s.get("spent"):
        most = R.RULES["story_budget"]
        add(f"- Used of its share: {s['spent']['calls']} of {most['calls']} questions, {s['spent']['tokens']} of {most['tokens']} tokens, {round(s['spent']['neurons'])} of {most['neurons']} neurons")
    if s.get("repair_history"):
        add("\n## Scoped repair history (private)\n")
        for row in s["repair_history"]:
            add(f"- Draft {row['draft']+1}: {row['mode']} / {row['outcome']}; targets {row['target_count']}; usage {row.get('usage',{})}")
    if s.get("research"):
        r = s["research"]
        add(f"\n## Research behind the idea\n\n- Evidence: {r['evidence']}")
        if r.get("chosen"):
            c = r["chosen"]
            add(f"- Chosen by {NAMES[r['judge']['provider']]} with {c['score']:g}/100: {c['judged']}\n- Techniques: {', '.join(r['techniques']) or 'none named'}\n- Why these: {c['why']}\n- Known weakness: {c['weakness']}\n- Originality (word comparison only): {c['originality']['level']}")
            add("- Not chosen:\n" + "\n".join(f"  - {o['title']}: {o['premise']} ({o['score'] if o['score'] is not None else 'refused'}; {o['reason']})" for o in r["others"]))
    add("\nAI scores are editorial estimates. They do not predict how many people keep watching.\n\n## Scores\n")
    if s["reviews"]:
        add("| Category | Max | " + " | ".join(f"{NAMES[r['provider']]} (rev {r['revision']})" for r in s["reviews"]) + " |\n|---|---:|" + "---:|" * len(s["reviews"]))
        for name, most in R.WEIGHTS.items():
            add(f"| {name} | {most} | " + " | ".join(f"{r['scores'][name]['points']:g}" if r["scores"] else "–" for r in s["reviews"]) + " |")
        add("| **Total** | 100 | " + " | ".join(f"**{r['total']:g}**" if r["scores"] else "–" for r in s["reviews"]) + " |")
        add("| Verdict | | " + " | ".join("approve" if r["approved"] else "change" for r in s["reviews"]) + " |")
    else:
        add("No review yet.")
    add("\n## Who did what\n")
    for n, x in enumerate(s["drafts"]):
        w = x["writer"]
        add(f"- Draft {n + 1} (revision {x['revision']}{', repair ' + str(x['repair']) if x['repair'] else ''}): written by {NAMES[w['provider']]} `{w['model']}`, {len(R.words(x['story']))} words"
            + (". Code checks: " + "; ".join(x["code_check"]) if x["code_check"] else ". Code checks passed"))
    for r in s["reviews"]:
        add(f"- Revision {r['revision']} judged by {NAMES[r['provider']]} `{r['model']}`")
    add("\n## Criticism\n")
    for i in s["issues"]:
        mark = "✅ solved" if i["state"] == "resolved" else "❗ open"
        add(f"- **{i['id']} {mark}** · {i['kind']} · {i['severity']} · {', '.join([NAMES.get(i['by'], i['by'])] + [NAMES.get(a, a) for a in i.get('also', [])])}, revision {i['revision']}\n"
            f"  - Problem: {i['problem']}" + (f" (location {i['location']})" if i.get("location") else "") + (f"\n  - Words: “{i['quote']}”" + ("" if i["quoted"] else " (these exact words are not in the text)") if i["quote"] else "")
            + (f"\n  - Suggestion: {i['fix']}" if i["fix"] else "") + (f"\n  - Proof: {i['proof']}" if i["proof"] else ""))
    if not s["issues"]:
        add("None.")
    add("\n## What the reviewers based their points on\n")
    for r in s["reviews"]:
        if r["scores"]:
            add(f"**{NAMES[r['provider']]}, revision {r['revision']}**\n" + "\n".join(f"- {k} {v['points']:g}/{R.WEIGHTS[k]}: {v['evidence']}" for k, v in r["scores"].items()) + "\n")
    add("## What changed between the versions\n")
    for c in d["comparisons"]:
        add(f"### Draft {c['from_draft'] + 1} → draft {c['to_draft'] + 1}\n{c['words'][0]} → {c['words'][1]} words, {c['kept']} sentences unchanged, {len(c['removed'])} removed, {len(c['added'])} new.\n\n"
            f"Opening before: {c['opening'][0]}\n\nOpening now: {c['opening'][1]}\n")
        add("\n".join("- − " + t for t in c["removed"][:25]) + "\n" + "\n".join("- + " + t for t in c["added"][:25]) + "\n")
    if not d["comparisons"]:
        add("Only one version was reviewed.\n")
    if s["fallbacks"]:
        add("## Provider trouble and fallbacks\n")
        for f in s["fallbacks"]:
            add(f"- {f['stage']}, revision {f['revision']}: {f['provider']} – {f['kind']}: {f['detail']}")
    if s.get("split_attempts"):
        add("\n## Episode planning attempts (private)\n")
        for attempt in s["split_attempts"]:
            add("- " + ("; ".join(attempt["errors"]) if attempt["errors"] else "Passed") + "\n")
    if s.get("plan"):
        p = s["plan"]
        add(f"\n## Episode plan\n\n- Story type: {p['story_type']}\n- Story: {p['story_words']} words\n- Episodes: **{p['episode_count']}**, together about {p['estimated_total_duration_seconds']} seconds (estimate)\n- Why: {p['planning_reason']}\n"
            f"- Central question: {p['continuity'].get('central_question') or 'none (allowed for this type)'}\n- Continuity: text complete and in order: {'yes' if p['continuity']['text_complete'] else 'NO'}; {p['continuity']['questions_opened']} questions opened, left open on purpose: {'; '.join(p['continuity']['questions_left_open']) or 'none'}\n")
        for e in p["episodes"]:
            add(f"- Episode {e['episode_number']}: about {e['estimated_duration_seconds']} s, {e['words']} words{' (' + str(e['words_to_shorten']) + ' of them must be shortened for speaking)' if e.get('words_to_shorten') else ''}. Feeling: {e['emotional_progression'] or 'not named'}. Answers: {'; '.join(e['resolved_questions']) or 'nothing earlier'}. "
                f"{'Payoff: ' + e['payoff'] if e['is_final'] else 'Ends on: ' + e['cliffhanger']}\n  - Checks: " + ", ".join(("✅ " if ok else "⚠️ ") + name for name, ok in e["checks"].items()) + ("\n  - Please look at: " + "; ".join(e["look_at"]) if e.get("look_at") else "")
                + "".join(f"\n  - No break after scene {m['after_scene']}: {m['why']}" for m in e["merged_scenes"]))
    if s["parts"]:
        add("\n## Episodes\n")
        for p in s["parts"]:
            add(f"### {p['part']}. {p['title']}\n- Opening: {p['hook']}\n- Reveal: {p['reveal']}\n- Contrast: {p['contrast']}\n- Urgency: {p['urgency']}\n- Proof: {p['proof']}\n- Payoff: {p['payoff']}\n"
                f"- Cliffhanger: {p['cliffhanger'] or '– (finale)'}\n- Question for viewers: {p['question'] or '–'}\n\n{p['text']}\n")
    for x in s["scripts"]:
        count = len(R.words(" ".join(q["narration"] for q in x["script"]["shots"])))
        source = len(R.words(s["parts"][x["part"] - 1]["text"])) if len(s["parts"]) >= x["part"] else 0
        add(f"\nEpisode {x['part']}: {source} words approved, {count} spoken, about {R.seconds(count, len(x['script']['shots']))} s (estimate; the finished sound is measured when the film is made)\n")
        add(f"Shot script part {x['part']}: {len(x['script']['shots'])} shots by {NAMES[x['writer']['provider']]}, all scene and retention rules passed after {x['tries']} try/tries")
    if s.get("faith_by"):
        add(f"\nFaithfulness of the episodes checked by {NAMES[s['faith_by']['provider']]}: {'faithful' if s['faith_by']['faithful'] else 'problems found'}")
    if s["drafts"]:
        add("\n## Newest complete story\n\n" + s["drafts"][-1]["story"])
        if len(s["drafts"]) > 1:
            add("\n## First draft\n\n" + s["drafts"][0]["story"])
    return scrub("\n".join(L)) + "\n"

