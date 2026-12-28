"""How many episodes does a FINISHED, approved story need? The story decides; nobody plans a number before.

One AI answer marks the natural scenes of the text (where they start, what is revealed, which questions open and close).
Everything else is counted here: which cuts are allowed, how long each episode is, whether each one is worth an evening,
and the smallest number of episodes that keeps all of that. The text itself is never changed, only cut between sentences."""
import re

from . import studio_rules as R

E = R.RULES["episodes"]
TEXTS = ("title", "reveal", "contrast", "urgency", "proof", "emotion", "ask")


def lines_of(story):
    "-> (sentences, where each one starts). Joined again they are exactly the story"
    spans = [m.start() for m in re.finditer(r"[^।!?\n]+[।!?]*[\"”’']*\s*", story)]
    return [story[a:b].strip() for a, b in zip(spans, spans[1:] + [len(story)])], spans


def instructions(genre):
    t = R.TYPES[genre]
    return f"""You are the story analyst of a Hindi storytelling channel. The story below is finished and approved. Do not change a word and do not say how many episodes it should have.
Mark its natural scenes: a scene ends where the place, the time, the goal or the knowledge changes. Usually 2 to 14 scenes; a scene rarely has more than 90 words, so cut finer when in doubt.
For every scene:
- "start": number of its first sentence
- "title": short Hindi title that gives nothing away
- "reveal": Hindi, what the audience newly learns here; "" when there is nothing new. Be strict, never invent one.
- "contrast": Hindi, which expectation is turned around, or ""
- "urgency": Hindi, what is lost if nobody acts now, or ""
- "proof": Hindi, the visible object or action that proves it, or ""; "proof_words": 1 to 4 words copied exactly from this scene that show the proof
- "emotion": one English word for the feeling at the end of the scene
- "opens": questions that the audience now asks, each {{"id":"Q1","text":"Hindi question"}}; the central question is Q1
- "answers": ids of earlier questions that are answered here
- "pull": 0 to 3, how strongly a viewer wants to know what comes next at the end of this scene (3 = {t["boundary"]}; 0 = calm)
- "ask": {"one Hindi question that lets viewers predict, find a clue or judge" if t["ask"] == "always" else 'a Hindi question to viewers only if it comes naturally from the scene, else ""'}, like {" / ".join(R.RULES["question_examples"][:2])} Never say that comments decide anything; never ask to like, share or follow.
Return ONLY JSON: {{"scenes":[{{"start":1,"title":"","reveal":"","contrast":"","urgency":"","proof":"","proof_words":"","emotion":"","opens":[],"answers":[],"pull":0,"ask":""}}]}}"""


def scenes(story, data):
    "the analyst's answer -> checked scenes with their exact text. ValueError tells what is wrong"
    lines, spans = lines_of(story)
    rows = data.get("scenes")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 24 or any(not isinstance(r, dict) for r in rows):
        raise ValueError("1 to 24 scenes are needed")
    starts = [r.get("start") for r in rows]
    if any(isinstance(n, bool) or not isinstance(n, int) for n in starts) or starts[0] != 1 or starts != sorted(set(starts)) or starts[-1] > len(lines):
        raise ValueError("the scenes must start with sentence 1 and follow each other")
    cuts = [0] + [spans[n - 1] for n in starts[1:]] + [len(story)]
    out, opened, closed, seen = [], {}, set(), []
    for i, r in enumerate(rows):
        s = {k: str(r.get(k) or "").strip()[:240] for k in TEXTS}
        s.update(text=story[cuts[i]:cuts[i + 1]], n=i + 1, words=len(R.words(story[cuts[i]:cuts[i + 1]])), notes=[])
        pull = r.get("pull")
        s["pull"] = pull if isinstance(pull, int) and not isinstance(pull, bool) and 0 <= pull <= 3 else 0
        shown = " ".join(str(r.get("proof_words") or "").split()).strip("।!?\"”“ ")
        if s["proof"] and (not shown or shown not in " ".join(s["text"].split())):
            s["notes"].append("the proof is not in the text")
            s["proof"] = ""
        if s["reveal"] and any(R.same_words(s["reveal"], old) > .8 for old in seen):
            s["notes"].append("repeats an earlier reveal")
            s["reveal"] = ""
        if s["reveal"]:
            seen.append(s["reveal"])
        s["answers"] = [q for q in dict.fromkeys(map(str, r.get("answers") or [])) if q in opened and q not in closed]
        closed |= set(s["answers"])
        s["opens"] = []
        for q in r.get("opens") or []:
            if isinstance(q, dict) and str(q.get("text") or "").strip() and str(q.get("id")) not in opened:
                opened[str(q["id"])] = str(q["text"]).strip()[:200]
                s["opens"].append(str(q["id"]))
        s["open_after"] = [q for q in opened if q not in closed]
        out.append(s)
    if "".join(s["text"] for s in out) != story:
        raise ValueError("the scenes are not exactly the story")
    return out, opened


def seconds(count, rate=None):
    "estimated reel length of so many story words; the shot script tightens a long section to at most spoken_max words"
    return round(min(count, E["spoken_max"]) / (rate or E["words_per_second"]) + 3)


def worth(rows, last, first):
    "may these scenes be one episode? -> list of reasons against it"
    size, against = sum(s["words"] for s in rows), []
    if size > E["max_words"]:
        against.append(f"too long ({size} words)")
    if size < E["min_words"]:
        against.append(f"too short ({size} words)")
    for key in ("reveal", "contrast", "urgency", "proof"):
        if not any(s[key] for s in rows):
            against.append(f"no {key}")
    if not last and not rows[-1]["open_after"]:
        against.append("no open question at its end")
    if not last and rows[-1]["pull"] < 1:
        against.append("its end does not make anybody curious")
    return against


def choose(rows):
    """Best cut of all possible cuts: as few episodes as possible, strong ends, fair lengths.
    -> list of (first scene, last scene) or None when no cut is good enough"""
    n, c, best = len(rows), E["cost"], {(0, 0): (0.0, [])}
    for k in range(1, min(E["max"], n) + 1):
        for b in range(1, n + 1):
            for a in range(b):
                if (a, k - 1) not in best or worth(rows[a:b], b == n, a == 0):
                    continue
                part, size = rows[a:b], sum(s["words"] for s in rows[a:b])
                cost = c["episode"] + c["tired"] * max(0, k - c["tired_from"]) + abs(size - E["good_words"]) / c["length"]
                if size > E["full_words"]:             # possible, but the shot script must tighten a lot: only when nothing else works
                    cost += c["tight"]
                if b < n:
                    cost += c["weak_end"] * (3 - part[-1]["pull"])
                if a and not any(s["answers"] for s in part):
                    cost += c["nothing_answered"]
                total = best[a, k - 1][0] + cost
                if (b, k) not in best or total < best[b, k][0]:
                    best[b, k] = (total, best[a, k - 1][1] + [(a, b)])
    ends = [best[n, k] for k in range(1, min(E["max"], n) + 1) if (n, k) in best]
    return min(ends, key=lambda x: x[0])[1] if ends else None


def problem(rows, opened):
    "why there is no good cut, as a task for the writer (the story then goes through the normal review again)"
    total, good = sum(s["words"] for s in rows), [s for s in rows if s["reveal"]]
    room = max(1, len(good)) * E["full_words"]
    if total > E["max"] * E["max_words"]:
        return f"The story has {total} words; at most {E['max'] * E['max_words']} can be shown."
    if total > room:
        return f"The story has {total} words but only {len(good)} new reveal(s). Do not add filler: shorten it to about {room - 30} words, or let the long stretches bring a real discovery."
    whole = worth(rows, True, True)
    missing = [w for w in whole if w.startswith("no ")]
    if missing:
        return "The whole story lacks: " + ", ".join(m[3:] for m in missing) + ". Show it by an object or an action."
    big = max(rows, key=lambda s: s["words"])
    if big["words"] > E["max_words"]:
        return f"One scene runs {big['words']} words without a turn. Shorten it or let something change in the middle."
    weak = [s["n"] for s in rows[:-1] if s["pull"] < 1 or not s["open_after"]]
    if not weak:
        return f"The scenes ({', '.join(str(s['words']) for s in rows)} words) cannot be grouped into reels of {E['min_words']} to {E['max_words']} words. Move the discoveries closer together, or shorten the longest scene."
    return f"No natural place to pause: after scene(s) {', '.join(map(str, weak[:6]))} no question is open. Let discoveries raise the next question earlier, or shorten the story to one reel (about {E['full_words'] - 20} words)."


def plan(story_id, genre, story, data, title="", rate=None):
    """-> (plan, parts) or (None, reason). The plan is the report, the parts go on to the shot scripts."""
    rows, opened = scenes(story, data)
    lost = [q for q in rows[-1]["open_after"]]
    if lost and (lost[0] == next(iter(opened), None) or not R.TYPES[genre]["open_ending"]):
        return None, "The ending leaves a question open: " + "; ".join(opened[q] for q in lost[:3])
    cut = choose(rows)
    if not cut:
        return None, problem(rows, opened)
    parts, episodes, count, before = [], [], len(cut), []
    for i, (a, b) in enumerate(cut, 1):
        part, last = rows[a:b], i == count
        first = lambda key: next((s[key] for s in part if s[key]), "")
        text = "".join(s["text"] for s in part)
        size, still = sum(s["words"] for s in part), part[-1]["open_after"]
        hook, solved = lines_of(text)[0][0], [q for s in part for q in s["answers"]]
        new = " ".join(s["reveal"] for s in part if s["reveal"])
        cliff = "" if last else opened[next((q for q in reversed(part[-1]["opens"]) if q in still), still[-1])]
        ask = next((s["ask"] for s in reversed(part) if s["ask"]), "")
        payoff = "; ".join(opened[q] for q in solved) or first("reveal")
        parts.append(dict(part=i, title=title if count == 1 and title else first("title") or f"भाग {i}", hook=hook, reveal=new, contrast=first("contrast"), urgency=first("urgency"), proof=first("proof"),
                          payoff=payoff, cliffhanger=cliff, question=ask, text=text))
        moods = [s["emotion"] for s in part if s["emotion"]]
        merged = [dict(after_scene=rows[j]["n"], why="both sides fit into one reel" if not worth(rows[j:j + 1], False, False) else "; ".join(worth(rows[a:j + 1], False, not a)[:2] or worth(rows[j + 1:b], last, False)[:2] or ["fewer, fuller episodes are better"])) for j in range(a, b - 1)]
        alone = i > 1 and sum(s["words"] for s in rows[cut[i - 2][0]:b]) <= E["max_words"]
        episodes.append(dict(episode_number=i, words=size, estimated_duration_seconds=seconds(size, rate), hook=hook, central_question=opened[still[0]] if still else next(iter(opened.values()), ""), new_reveal=new, contrast=first("contrast"), urgency=first("urgency"),
                             proof=first("proof"), emotional_progression=" → ".join(dict.fromkeys(moods)), resolved_questions=[opened[q] for q in solved], unresolved_questions=[opened[q] for q in still], is_final=last, merged_scenes=merged,
                             **({"payoff": payoff} if last else {"cliffhanger": cliff}),
                             checks={"new information": bool(new), "something changes": len(set(moods)) > 1 or bool(first("contrast")), "a feeling": bool(moods), "a reason to stay after ten seconds": "?" in hook or bool(part[0]["opens"] or part[0]["urgency"] or before),
                                     "it would be missed": bool(new or solved), "cannot be merged": count == 1 or not alone, "honest curiosity at the end": last or bool(cliff), "worth an evening": not worth(part, last, i == 1)}))
        before = still
    total, reveals = sum(s["words"] for s in rows), sum(bool(s["reveal"]) for s in rows)
    why = (f"{total} words, {len(rows)} scenes and {reveals} real discoveries. " + ("Everything fits into one reel, so it is one complete story." if count == 1 else
           f"One reel comfortably holds {E['full_words']} story words, so {count} is the smallest number in which every episode has its own discovery" + (" and ends on an open question." if count > 1 else ".")))
    return dict(story_id=story_id, story_type=genre, episode_count=count, story_words=total, estimated_total_duration_seconds=sum(e["estimated_duration_seconds"] for e in episodes), planning_reason=why, episodes=episodes,
                continuity=dict(text_complete="".join(p["text"] for p in parts) == story, in_order=[p["part"] for p in parts] == list(range(1, count + 1)), questions_opened=len(opened), questions_left_open=[opened[q] for q in lost])), parts
