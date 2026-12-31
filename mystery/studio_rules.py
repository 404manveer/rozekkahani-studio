"""Permanent story rules. One file (studio_rules.json) feeds the writer, every reviewer and the code checks below.

Code checks only what code can really know: length, opening line, worn phrases, baits, unsafe words, drawable staging.
They say nothing about whether people will like a story; that stays an editorial estimate."""
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:                     # the older evening modules import each other by bare name
    sys.path.insert(0, str(HERE))
import validate_scene as scene                    # noqa: E402  (what the film engine can draw; read only)
from validate_retention import same as same_words  # noqa: E402

RULES = json.loads((HERE / "studio_rules.json").read_text(encoding="utf-8"))
TYPES = RULES["story_types"]                       # the only list of story types; a new one is one more entry in the JSON file
RULES.update(genres=[n for n, t in TYPES.items() if t["slot"] == "evening"], genre_brief={n: t["brief"] for n, t in TYPES.items()},
             always_ask=[n for n, t in TYPES.items() if t["ask"] == "always"])
WEIGHTS = RULES["weights"]
assert sum(WEIGHTS.values()) == 100, "scores must add up to 100"
CRITICAL = set(RULES["critical_kinds"])
KINDS = sorted(CRITICAL | {"hook", "curiosity", "originality", "logic", "predictable", "emotion", "pacing",
                           "ending", "interaction", "language", "motivation", "staging"})


def forms_for(genre):
    "the ways of telling that fit this type"
    return [n for n, f in RULES["forms"].items() if n != "_" and (f["genres"] == "all" or genre in f["genres"].split())]


def seconds(count, shots, rate=None):
    "length of a spoken reel. Measured on 29 Dec 2026 with the real voice: 2.9 words a second plus 0.55 s for every shot; within 3% on three finished parts"
    e = RULES["episodes"]
    return round(count / (rate or e["words_per_second"]) + shots * e["shot_pause"])


BLOCKS = {k: v for k, v in RULES["building_blocks"].items() if k != "_"}


def blocks(raw):
    "the structure in fixed words; unknown words are left out"
    return {k: raw[k] for k, allowed in BLOCKS.items() if isinstance(raw, dict) and raw.get(k) in allowed}


def same_build(a, b):
    "how many of the named building blocks are equal -> 0 to 7. Only counts when both structures are complete"
    return sum(a[k] == b[k] for k in BLOCKS) if len(a) == len(b) == len(BLOCKS) else 0


def threshold():
    value = float(os.getenv("STUDIO_THRESHOLD") or RULES["approval_threshold"])
    if not 0 <= value <= 100:
        raise ValueError("STUDIO_THRESHOLD must be 0 to 100")
    return value


def _lines(*names):
    out = []
    for name in names:
        value = RULES[name]
        out += list(value.values()) if isinstance(value, dict) else value
    return "\n".join("- " + x for x in out)


STAGE = f"""Our film engine can only draw these things, so tell the story with them:
- places: front (outside an old haveli), court (haveli courtyard with a well), lane (village lane), pit (bottom of a dry well), room (old room with chest and mirror), corridor (long corridor of doors), forest (dark forest path)
- people: {", ".join(scene.TYPES)} (white_lady never speaks); at most 5 people in the whole story
- actions: {", ".join(scene.DO)}
- objects in the hand or in close-up: {", ".join(scene.PROPS)}"""


FORM = "\nWAY OF TELLING for this story: {}"


def genre_rules(genre):
    t = TYPES[genre]
    common = ("The hero tells it as I. Establish a rule or risk early, then break it with a consequence. "
              "Show two or three visible clues before the payoff; every action has a reason. "
              "No moral lesson. End with a meaningful new discovery that earns its place.")
    if t["slot"] == "morning":
        return common + " Child-safe, warm, no horror or coercion. The payoff can be surprising and hopeful."
    if genre == "horror":
        return common + " The ghost is real, never only a human trick. End with a chill; no full-screen ghost scare."
    return common + " No mandatory supernatural character or scare."


def staging_rules(genre):
    if TYPES[genre]["slot"] == "morning":
        return ("Morning cartoon images: three or fewer consistent characters; describe each action and visible clue, "
                "a place, camera and warm lighting. Return 4 to 24 staging rows; each must have nonempty moment, place and action. Every shot must be drawable as one readable tableau.")
    return STAGE + "\nReturn 4 to 24 staging rows, each with a place, action and optional object from the allowed values."


def writer_rules(genre, form=""):
    t = TYPES[genre]
    return f"""{t["brief"]}{FORM.format(RULES["forms"][form]["brief"]) if form else ""}
Opening for this type: {t["hook"]} Feeling: {t["emotional_goal"]} Pace: {t["pacing"]} Reveals: {t["reveals"]} Ending: {t["ending"]} Care: {t["safety"]}

THE FOUR ANTI-BOREDOM PRINCIPLES (every part of the story needs all four)
{_lines("principles")}
OPENING
{_lines("opening")}
LANGUAGE
{_lines("language")}
Hard measured limits: at most {RULES["limits"]["sentence_words"]} words per sentence, average at most {RULES["limits"]["average_sentence_words"]}.
STRUCTURE
{_lines("structure")}
SAFETY AND ORIGINALITY
{_lines("safety")}
Never use these worn phrases: {", ".join(RULES["worn_phrases"])}

{genre_rules(genre)}
{staging_rules(genre)}"""


def reviewer_rules(provider, genre=None):
    points = ", ".join(f"{k} (max {v})" for k, v in WEIGHTS.items())
    return f"""{RULES["focus"][provider]}
You did not write this story. Judge the whole Hindi story strictly, as a first-time viewer who can swipe away.
THE STORY MUST FOLLOW THESE RULES
{genre_rules(genre) if genre else ""}
{_lines("principles", "opening", "language", "structure", "safety")}
Scoring points: {points}. How to score: 0 = missing, half of the points = ordinary, 85% or more = really ready for viewers. Give points only for what you can prove with words from the story.
Also check, and raise an issue when it is not so: (1) the chain reveal → contrast → urgency → proof really hangs together, it is not four separate things; (2) every clue fits the ending and no two clues contradict each other; (3) somebody who hears only the first 25 words can say what is strange and what is at stake; (4) the text sounds like a person talking, not like a book."""


def words(text):
    return re.findall(r"[\u0900-\u0963\u0966-\u097Fa-zA-Z0-9]+", text or "")


def sentences(text):
    return [s.strip() for s in re.findall(r"[^।!?\n]+[।!?]*[\"”’']*", text or "") if s.strip()]


def _found(text, name):
    low = text.lower()
    return [p for p in RULES[name] if p.lower() in low]


def _staging(rows):
    problems = []
    allowed = dict(place=scene.SETS, action=scene.DO, object=scene.PROPS)
    if not isinstance(rows, list) or not 4 <= len(rows) <= 24:
        return ["staging needs 4 to 24 rows, one for every important action"]
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            return [f"staging row {i} is not an object"]
        for key, values in allowed.items():
            value = str(row.get(key) or "")
            if key == "object" and not value:
                continue
            if value not in values:
                problems.append(f"staging row {i}: {key} '{value[:30]}' cannot be drawn")
    return problems


def check_story(draft, genre=None):
    """-> [(kind, message)] for the complete story. An empty list means: may go to the reviewers."""
    story, limits, out = str(draft.get("story") or ""), RULES["limits"], []
    count = len(words(story))
    if not re.search("[अ-ह]", story):
        return [("format", "the story is not in Devanagari Hindi")]
    if not limits["min_words"] <= count <= limits["max_words"]:
        out.append(("pacing", f"the story has {count} words; it needs {limits['min_words']} to {limits['max_words']}"))
    first = (sentences(story) or [""])[0]
    if len(words(first)) > limits["opening_words"]:
        out.append(("hook", f"the first line has {len(words(first))} words; at most {limits['opening_words']}"))
    opening = " ".join(story.split()[:40])
    if _found(opening, "banned_openings"):
        out.append(("hook", "the story opens like an introduction; start inside the situation"))
    unsafe = [w for w in scene.UNSAFE if w.lower() in story.lower()]
    if unsafe:
        out.append(("safety", "remove: " + ", ".join(unsafe)))
    if _found(story, "bait"):
        out.append(("interaction", "no like, share, follow or subscribe requests inside the story"))
    if _found(story, "false_control"):
        out.append(("interaction", "do not claim that comments decide the story; it is already finished"))
    if _found(story, "moral_phrases"):
        out.append(("ending", "remove the moral lesson"))
    worn = _found(story, "worn_phrases")
    if worn:
        out.append(("language", "worn suspense phrases: " + ", ".join(worn)))
    lengths = [len(words(s)) for s in sentences(story)]
    longest, usual = max(lengths, default=0), sum(lengths) / max(1, len(lengths))
    if longest > limits["sentence_words"] or usual > limits["average_sentence_words"]:
        out.append(("language", f"written for the eye, not for the ear: the longest sentence has {longest} words (at most {limits['sentence_words']}), the average is {usual:.0f} (at most {limits['average_sentence_words']})"))
    stiff = sorted(set(words(story)) & set(RULES["stiff_words"]))
    if stiff:
        out.append(("language", "nobody says these words at home: " + ", ".join(stiff)))
    said = len(re.findall(r"[\"“][^\"”]+[\"”]", story))
    if said < limits["min_dialogue_lines"]:
        out.append(("language", f"only {said} spoken lines in quotes; at least {limits['min_dialogue_lines']}"))
    for name in ("title", "concept", "secret"):
        if not str(draft.get(name) or "").strip():
            out.append(("format", f"'{name}' is missing"))
    cast = draft.get("cast")
    if (not isinstance(cast, dict) or not 2 <= sum(not str(n).endswith("_photo") for n in cast) <= 5 or len(cast) > 7      # x_photo = an old picture of x
            or any(not isinstance(v, dict) or v.get("type") not in scene.TYPES for v in cast.values())
            or not all(re.fullmatch("[a-z_]{2,20}", n) and n != "narrator" for n in cast)):
        out.append(("staging", "cast must be 2 to 5 people: {\"latin_name\":{\"type\":one of " + ", ".join(scene.TYPES) + "}}"))
    if genre and TYPES[genre]["slot"] == "morning":
        if isinstance(cast, dict) and (len(cast) > 3 or any(isinstance(v, dict) and v.get("type") in ("white_lady", "ghost_child") for v in cast.values())):
            out.append(("staging", "morning cartoons have at most three characters and no horror figures"))
        staging = draft.get("staging")
        if not isinstance(staging, list) or not 4 <= len(staging) <= 24 or any(not isinstance(row, dict) or not all(str(row.get(k) or "").strip() for k in ("moment", "place", "action")) for row in staging):
            out.append(("staging", "morning staging needs 4 to 24 drawable moments"))
        return out
    return out + [("staging", p) for p in _staging(draft.get("staging"))]


STOP = set("और एक यह वह ये वो वे था थी थे है हैं को का की के में से पर ने तो भी ही कि जो अब the a an of is in and to".split())


def generic(text, least=2):
    "True for a field that is filled but says nothing: 'कुछ नया पता चला'"
    real = {w for w in words(text) if w not in STOP and w.lower() not in RULES["generic_words"]}
    return len(real) < least


def shares_words(text, scene_text):
    "does the claim have at least one meaningful word (or its beginning) in common with the scene?"
    stems = {w[:3] for w in words(scene_text) if w not in STOP and len(w) > 2}
    return any(w[:3] in stems for w in words(text) if w not in STOP and len(w) > 2)


def check_parts(story, parts, genre=""):
    """The episodes: exact text, right order, fair length, every episode earns its evening. One to `max` episodes. -> [message]"""
    out, limits = [], RULES["episodes"]
    if not isinstance(parts, list) or not 1 <= len(parts) <= limits["max"]:
        return [f"one to {limits['max']} episodes are possible"]
    if "".join(p.get("text", "") for p in parts) != story:
        out.append("the episodes are not exactly the approved text")
    if [p.get("part") for p in parts] != list(range(1, len(parts) + 1)):
        out.append("the episodes are not numbered 1, 2, 3 ...")
    seen = []
    for p in parts:
        n, last = p.get("part"), p is parts[-1]
        for key in ("title", "hook", "reveal", "contrast", "urgency", "proof", "payoff"):
            if not str(p.get(key) or "").strip():
                out.append(f"episode {n}: '{key}' is missing")
        size = len(words(p.get("text")))
        if not limits["min_words"] <= size <= limits["max_words"]:
            out.append(f"episode {n} has {size} words; {limits['min_words']} to {limits['max_words']}")
        reveal = str(p.get("reveal") or "")
        if any(same_words(reveal, old) > .8 for old in seen):     # the live channel's own rule; caught here, where it can still be repaired
            out.append(f"episode {n} repeats an earlier reveal")
        seen.append(reveal)
        if bool(str(p.get("cliffhanger") or "").strip()) == last:
            out.append("the last episode must not have a cliffhanger" if last else f"episode {n} needs a cliffhanger")
        if genre in RULES["always_ask"] and "?" not in str(p.get("question") or ""):
            out.append(f"episode {n} needs a question that lets viewers predict, find the clue or judge the decision")
        asked = " ".join(str(p.get(k) or "") for k in ("question", "cliffhanger", "hook"))
        if _found(asked, "false_control"):
            out.append(f"episode {n}: comments do not decide the next one; ask for a prediction instead")
        if _found(asked, "bait"):
            out.append(f"episode {n}: no like, share or follow requests")
    return out


def same_idea(a, b):
    "0 to 1: how much of the shorter idea is also in the other one"
    stop = set("the a an of and to in is his her who that with for on by from at it as he she was has are be एक का की के है में से और ने को पर".split())
    x, y = ({w.lower() for w in words(t)} - stop for t in (a, b))
    return len(x & y) / max(1, min(len(x), len(y))) if min(len(x), len(y)) >= 4 else 0.0

