"""How many episodes does a FINISHED, approved story need? The story decides; nobody plans a number before.

One AI answer marks the natural scenes of the text (where they start, what is revealed, which questions open and close).
Everything else is counted here: which cuts are allowed, how long each episode is, whether each one is worth an evening,
and which cut loses least: few episodes, strong ends, and as little shortening of the approved text as possible.
The text itself is never changed here, only cut between sentences."""
import re

from . import studio_rules as R

E = R.RULES["episodes"]
TEXTS = ("title", "reveal", "contrast", "urgency", "proof", "emotion", "ask")


def lines_of(story):
    "-> (sentences, where each one starts). Joined again they are exactly the story"
    spans = [m.start() for m in re.finditer(r"[^।!?\n]+[।!?]*[\"”’']*\s*", story)]
    return [story[a:b].strip() for a, b in zip(spans, spans[1:] + [len(story)])], spans



def spoken_lines(text):
    """Plan visual spans, not sentences. Prefer punctuation near a clip boundary.
    Whitespace-normalized source must round-trip; no punctuation is inserted.
    The existing renderer voices each span separately, so avoid mid-clause cuts
    where possible. Continuous audio / independent B-roll is a later renderer task.
    """
    limit = R.RULES["visual_pacing"]["morning_max_words_per_clip"]
    original = text.split()
    tokens = original[:]
    out = []
    while tokens:
        if len(tokens) <= limit:
            out.append(" ".join(tokens))
            break
        # Prefer a complete thought, then an explicit clause boundary. Do not
        # make tiny clips when a useful boundary is just a few words later.
        candidates = range(max(1, limit // 2), limit + 1)
        def strength(i):
            token = tokens[i-1].rstrip('\"”’')
            return 2 if token.endswith(("।", "?", "!", ".")) else 1 if token.endswith((",", ";", ":", "—")) else 0
        cut = max(candidates, key=lambda i: (strength(i), i))
        out.append(" ".join(tokens[:cut]))
        tokens = tokens[cut:]
    if len(out) <= MORNING_MAX_CLIPS or len(original) > limit * MORNING_MAX_CLIPS:
        return out
    # The greedy punctuation preference can yield 17 short clips even when
    # every word could fit in 16. Rebalance ONLY in that case. Keep the
    # original order, words and punctuation, with the same per-clip maximum.
    tokens=original[:]
    out=[]
    while tokens:
        remaining=MORNING_MAX_CLIPS-len(out)
        if len(tokens)<=limit:
            out.append(" ".join(tokens))
            break
        lower=max(1,limit//2,len(tokens)-limit*(remaining-1))
        def strength(i):
            token=tokens[i-1].rstrip('"”’')
            return 2 if token.endswith(("।","?","!",".")) else 1 if token.endswith((",",";",":","—")) else 0
        cut=max(range(lower,limit+1),key=lambda i:(strength(i),i))
        out.append(" ".join(tokens[:cut]))
        tokens=tokens[cut:]
    return out


# Morning renderer voices every approved word, unlike the evening compiler.
# Estimate conservatively for Gacrux; actual measured audio remains the final gate.
MORNING_MAX_SECONDS = 90
MORNING_MAX_CLIPS = 16
MORNING_WORD_RATE = 2.4


def morning_seconds(text, rate=None):
    lines = spoken_lines(text)
    pace = min(float(rate or MORNING_WORD_RATE), MORNING_WORD_RATE)
    # make.py: lead+tail=1.75s (first 1.5s), 0.9s adjacent overlap, min 3s.
    return round(sum(max(3.0, len(R.words(line)) / pace + (1.5 if i == 0 else 1.75))
                     for i, line in enumerate(lines)) - max(0, len(lines)-1)*.9, 1)


def morning_fits(text, rate=None):
    return 0 < len(spoken_lines(text)) <= MORNING_MAX_CLIPS and morning_seconds(text, rate) <= MORNING_MAX_SECONDS


def instructions(genre):
    t = R.TYPES[genre]
    morning = (" Morning narration must fit 90 seconds and at most 16 clips per episode; mark finer natural scene boundaries when necessary. Preserve every word." if t["slot"] == "morning" else "")
    return f"""You are the story analyst of a Hindi storytelling channel. The story below is finished and approved. Do not change a word and do not say how many episodes it should have.
Mark its natural scenes: a scene ends where the place, the time, the goal or the knowledge changes. Usually 2 to 14 scenes; a scene rarely has more than 90 words, so cut finer when in doubt.{morning}
For every scene:
- "start": number of its first sentence
- "title": short Hindi title that gives nothing away
- "reveal": Hindi, what the audience newly learns here; "" when there is nothing new. Be strict, never invent one.
- "contrast": Hindi, which expectation is turned around, or ""
- "urgency": Hindi, what is lost if nobody acts now, or ""
- "proof": Hindi, the visible object or action that proves it, or ""; "proof_words": 1 to 4 words copied exactly from this scene that show the proof
- "emotion": one English word for the feeling at the end of the scene
- "opens": questions that the audience now asks, each {{"id":"Q1","text":"Hindi question"}}
- "answers": ids of earlier questions that are answered here
- "pull": 0 to 3, how strongly a viewer wants to know what comes next at the end of this scene (3 = {t["boundary"]}; 0 = calm)
- "ask": {"one Hindi question that lets viewers predict, find a clue or judge" if t["ask"] == "always" else 'a Hindi question to viewers only if it comes naturally from the scene, else ""'}, like {" / ".join(R.RULES["question_examples"][:2])} Never say that comments decide anything; never ask to like, share or follow.
Besides the scenes give "central": the ONE question that carries the whole story: {{"question":"its id","clues":["2 to 6 words copied exactly from an earlier scene, which make the answer fair", "..."]}}. If the story has no such question, write {{"question":"","clues":[],"why":"one English sentence"}}. Never invent one.
Return ONLY JSON: {{"central":{{"question":"Q1","clues":[""]}},"scenes":[{{"start":1,"title":"","reveal":"","contrast":"","urgency":"","proof":"","proof_words":"","emotion":"","opens":[],"answers":[],"pull":0,"ask":""}}]}}"""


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
        for key in ("reveal", "contrast", "urgency", "proof"):
            if s[key] and R.generic(s[key], 1 if key == "proof" else 2):
                s["notes"].append(f"'{key}' says nothing concrete: {s[key]}")
                s[key] = ""
        if s["contrast"] and R.same_words(s["contrast"], s["reveal"]) > .9:
            s["notes"].append("the contrast only repeats the reveal")
            s["contrast"] = ""
        s["loose"] = [key for key in ("reveal", "contrast", "urgency") if s[key] and not R.shares_words(s[key], s["text"])]
        shown = " ".join(str(r.get("proof_words") or "").split()).strip("।!?\"”“ ")
        if s["proof"] and (not shown or shown not in " ".join(s["text"].split())):
            s["notes"].append("the proof is not in the text")
            s["proof"] = ""
        if s["reveal"] and any(R.same_words(s["reveal"], old) > .8 for old in seen):
            s["notes"].append("repeats an earlier reveal")
            s["reveal"] = ""
        if s["reveal"]:
            seen.append(s["reveal"])
        s["opens"] = []
        for q in r.get("opens") or []:
            if isinstance(q, dict) and str(q.get("text") or "").strip() and str(q.get("id")) not in opened:
                opened[str(q["id"])] = str(q["text"]).strip()[:200]
                s["opens"].append(str(q["id"]))
        # after "opens": a very short story may ask and answer inside one scene
        s["answers"] = [q for q in dict.fromkeys(map(str, r.get("answers") or [])) if q in opened and q not in closed]
        closed |= set(s["answers"])
        s["open_after"] = [q for q in opened if q not in closed]
        out.append(s)
    if "".join(s["text"] for s in out) != story:
        raise ValueError("the scenes are not exactly the story")
    return out, opened


def seconds(count, rate=None):
    "estimated reel length of so many story words; the shot script tightens a long section to at most spoken_max words, see cut_words()"
    return R.seconds(min(count, E["spoken_max"]), E["usual_shots"], rate)


def cut_words(count):
    "how many words of the approved text can not be spoken in one reel"
    return max(0, count - E["spoken_max"])


def central(data, rows, opened, genre):
    """-> (id of the central question, reason against the story). It is named by the analyst, not guessed from the order.
    ValueError: the answer has the wrong form. A reason: the story itself needs work."""
    c = data.get("central")
    if not isinstance(c, dict) or not isinstance(c.get("question"), str) or not isinstance(c.get("clues"), list):
        raise ValueError("'central' is missing: name the question that carries the story, or say that there is none")
    must, qid = R.TYPES[genre].get("central", "always") == "always", c["question"].strip()
    if not qid:
        return "", "The story has no central question that carries it from the first scene to the last. Let one concrete question arise at the beginning and be answered at the end." if must else ""
    if qid not in opened:
        raise ValueError(f"the central question {qid} is not among the opened questions")
    if qid in rows[-1]["open_after"]:
        return qid, "The ending leaves a question open: " + opened[qid]
    solved = next(i for i, r in enumerate(rows) if qid in r["answers"])
    flat = " ".join(" ".join(r["text"] for r in rows[:max(1, solved)]).split())
    fair = [x for x in c["clues"] if isinstance(x, str) and len(R.words(x)) >= 2 and " ".join(x.split()).strip("।!?\"”“ ") in flat]
    if must and not fair:
        return qid, "The answer to the central question comes from nowhere: no clue for it is visible before. Show one object or action early that makes the answer fair."
    return qid, ""


# mandatory: the plan is refused · review: handed to the writer of the scenes and shown to the owner · information: only shown
LEVEL = {"new information": "mandatory", "something changes": "mandatory", "honest curiosity at the end": "mandatory", "worth an evening": "mandatory",
         "a feeling": "review", "a reason to stay after ten seconds": "review", "it would be missed": "review", "cannot be merged": "information"}


def worth(rows, last, first, genre="", rate=None):
    "may these scenes be one episode? -> list of reasons against it"
    size, against = sum(s["words"] for s in rows), []
    if genre and R.TYPES[genre]["slot"] == "morning" and not morning_fits("".join(s["text"] for s in rows), rate):
        against.append("morning renderer duration or narration clip limit")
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
    "-> list of (first scene, last scene) or None when no cut is good enough"
    ways = options(rows)
    return min(ways.values(), key=lambda x: x[0])[1] if ways else None


def options(rows, genre="", rate=None):
    """The best cut for every possible number of episodes: {number: (cost, [(first scene, last scene), ...])}.
    Cost: every episode, words that would be lost, weak ends, unfair lengths, evenings that answer nothing."""
    n, c, best = len(rows), E["cost"], {(0, 0): (0.0, [])}
    for k in range(1, min(E["max"], n) + 1):
        for b in range(1, n + 1):
            for a in range(b):
                if (a, k - 1) not in best or worth(rows[a:b], b == n, a == 0, genre, rate):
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
    return {k: best[n, k] for k in range(1, min(E["max"], n) + 1) if (n, k) in best}


def reason(rows, ways, cut):
    "why this number? Only what was really compared"
    count, sizes = len(cut), lambda c: [sum(s["words"] for s in rows[a:b]) for a, b in c]
    lost = lambda c: sum(cut_words(x) for x in sizes(c))
    total, reveals = sum(sizes(cut)), sum(bool(s["reveal"]) for s in rows)
    text = f"{total} words, {len(rows)} scenes and {reveals} real discoveries. "
    if count == 1:
        return text + "Everything fits into one reel, so it is one complete story."
    fewer = [k for k in ways if k < count]
    if not fewer:
        return text + f"No cut into fewer than {count} episodes passes the rules: at most {E['max_words']} words each, its own discovery, contrast, urgency and proof, and an open question at its end."
    k = max(fewer)
    other = ways[k][1]
    why = []
    if lost(other) > lost(cut):
        why.append(f"about {lost(other)} words of the approved story could not be spoken (with {count}: {lost(cut)}), because one reel holds about {E['spoken_max']} spoken words")
    pull = lambda c: min((rows[b - 1]["pull"] for _, b in c[:-1]), default=3)
    if pull(other) < pull(cut):
        why.append("one evening would end on a weaker question")
    if not why:
        why.append("the lengths and ends are better balanced this way")
    return text + f"{k} episode{'s' if k > 1 else ''} would also be possible, but then " + " and ".join(why) + f". Every one of the {count} episodes has its own discovery and an honest ending."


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


def plan(story_id, genre, story, data, title="", rate=None, single=False):
    """-> (plan, parts) or (None, reason). The plan is the report, the parts go on to the shot scripts."""
    rows, opened = scenes(story, data)
    lost = [q for q in rows[-1]["open_after"]]
    main, against = central(data, rows, opened, genre)
    if against:
        return None, against
    if lost and not R.TYPES[genre]["open_ending"]:
        return None, "The ending leaves a question open: " + "; ".join(opened[q] for q in lost[:3])
    ways = options(rows, genre, rate)
    cut = (ways[1][1] if 1 in ways else None) if single else (min(ways.values(), key=lambda x: x[0])[1] if ways else None)
    if not cut:
        if R.TYPES[genre]["slot"] == "morning":
            blockers=worth(rows, True, True, genre, rate)
            facts=f"Whole story: {len(R.words(story))} words, {len(spoken_lines(story))} clips, estimated {morning_seconds(story,rate)} seconds."
            flags="; ".join(blockers) or "no approved grouping"
            rejected_proof=[str(r["n"]) for r in rows if "the proof is not in the text" in r["notes"]]
            if rejected_proof:
                flags+="; proof quote not found in scene(s) "+", ".join(rejected_proof)
            if single:
                return None, f"Single reel plan blocked: {flags}. {facts} Preserve approved story; repair only missing or invalid scene annotations."
            return None, f"No valid morning scene grouping: {flags}. {facts} Check renderer duration and natural boundaries without changing approved words."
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
        merged = [dict(after_scene=rows[j]["n"], why="both sides fit into one reel" if not worth(rows[j:j + 1], False, False, genre, rate) else "; ".join(worth(rows[a:j + 1], False, not a, genre, rate)[:2] or worth(rows[j + 1:b], last, False, genre, rate)[:2] or ["fewer, fuller episodes are better"])) for j in range(a, b - 1)]
        alone = i > 1 and sum(s["words"] for s in rows[cut[i - 2][0]:b]) <= E["max_words"]
        if alone and R.TYPES[genre]["slot"] == "morning":
            alone = morning_fits("".join(s["text"] for s in rows[cut[i - 2][0]:b]), rate)
        episodes.append(dict(episode_number=i, words=size, spoken_words_at_most=size if R.TYPES[genre]["slot"] == "morning" else min(size, E["spoken_max"]), words_to_shorten=0 if R.TYPES[genre]["slot"] == "morning" else cut_words(size), estimated_duration_seconds=morning_seconds(text, rate) if R.TYPES[genre]["slot"] == "morning" else seconds(size, rate), hook=hook, central_question=opened[main if main in still or not still else still[0]] if main or still else "", new_reveal=new, contrast=first("contrast"), urgency=first("urgency"),
                             proof=first("proof"), emotional_progression=" → ".join(dict.fromkeys(moods)), resolved_questions=[opened[q] for q in solved], unresolved_questions=[opened[q] for q in still], is_final=last, merged_scenes=merged,
                             **({"payoff": payoff} if last else {"cliffhanger": cliff}),
                             checks={"new information": bool(new), "something changes": len(set(moods)) > 1 or bool(first("contrast")), "a feeling": bool(moods), "a reason to stay after ten seconds": "?" in hook or bool(part[0]["opens"] or part[0]["urgency"] or before),
                                     "it would be missed": bool(new or solved), "cannot be merged": count == 1 or not alone, "honest curiosity at the end": last or bool(cliff), "worth an evening": not worth(part, last, i == 1, genre, rate)}))
        before = still
    failed = [(e["episode_number"], name) for e in episodes for name, good in e["checks"].items() if not good]
    hard = [f"episode {n}: {name}" for n, name in failed if LEVEL[name] == "mandatory"]
    if hard:
        return None, "These checks must be true for every episode: " + "; ".join(hard[:3])
    for e, p, (a, b) in zip(episodes, parts, cut):         # what nobody can prove by counting goes to the writer of the scenes and into the report
        e["look_at"] = [name for n, name in failed if n == e["episode_number"] and LEVEL[name] == "review"] + sorted({f"'{key}' of scene {s['n']} has no word in common with its text" for s in rows[a:b] for key in s["loose"]})
        p["look_at"] = "; ".join(e["look_at"])
    total, why = sum(s["words"] for s in rows), reason(rows, ways, cut)
    if R.TYPES[genre]["slot"] == "morning":
        why = f"{total} approved words in {len(rows)} natural scenes. Selected {len(cut)} episode(s), each within the estimated 90-second renderer and 16 narrated-clip limit, with no removed words and all mandatory scene checks."
    return dict(story_id=story_id, story_type=genre, episode_count=count, story_words=total, estimated_total_duration_seconds=sum(e["estimated_duration_seconds"] for e in episodes), planning_reason=why, episodes=episodes,
                continuity=dict(text_complete="".join(p["text"] for p in parts) == story, in_order=[p["part"] for p in parts] == list(range(1, count + 1)), central_question=opened.get(main, ""), questions_opened=len(opened), questions_left_open=[opened[q] for q in lost])), parts

