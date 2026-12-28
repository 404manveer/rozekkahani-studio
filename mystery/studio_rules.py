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
WEIGHTS = RULES["weights"]
assert sum(WEIGHTS.values()) == 100, "scores must add up to 100"
CRITICAL = set(RULES["critical_kinds"])
KINDS = sorted(CRITICAL | {"hook", "curiosity", "originality", "logic", "predictable", "emotion", "pacing",
                           "ending", "interaction", "language", "motivation", "staging"})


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


def writer_rules(genre):
    return f"""{RULES["genre_brief"][genre]}

THE FOUR ANTI-BOREDOM PRINCIPLES (every part of the story needs all four)
{_lines("principles")}
OPENING
{_lines("opening")}
LANGUAGE
{_lines("language")}
STRUCTURE
{_lines("structure")}
SAFETY AND ORIGINALITY
{_lines("safety")}
Never use these worn phrases: {", ".join(RULES["worn_phrases"])}

{STAGE}"""


def reviewer_rules(provider):
    points = ", ".join(f"{k} (max {v})" for k, v in WEIGHTS.items())
    return f"""{RULES["focus"][provider]}
You did not write this story. Judge the whole Hindi story strictly, as a first-time viewer who can swipe away.
THE STORY MUST FOLLOW THESE RULES
{_lines("principles", "opening", "language", "structure", "safety")}
Scoring points: {points}. How to score: 0 = missing, half of the points = ordinary, 85% or more = really ready for viewers. Give points only for what you can prove with words from the story."""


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


def check_story(draft):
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
    return out + [("staging", p) for p in _staging(draft.get("staging"))]


def check_parts(story, parts, genre=""):
    """The breakdown: exact text, fair length, every part earns the next evening. -> [message]"""
    out, limits = [], RULES["limits"]
    if not isinstance(parts, list) or len(parts) not in (4, 5):
        return ["four or five parts are needed"]
    if "".join(p.get("text", "") for p in parts) != story:
        out.append("the parts are not exactly the approved text")
    seen = []
    for p in parts:
        n, last = p.get("part"), p is parts[-1]
        for key in ("title", "hook", "reveal", "contrast", "urgency", "proof", "payoff"):
            if not str(p.get(key) or "").strip():
                out.append(f"part {n}: '{key}' is missing")
        size = len(words(p.get("text")))
        if not limits["min_part_words"] <= size <= limits["max_part_words"]:
            out.append(f"part {n} has {size} words; {limits['min_part_words']} to {limits['max_part_words']}")
        reveal = str(p.get("reveal") or "")
        if any(same_words(reveal, old) > .8 for old in seen):     # the live channel's own rule; caught here, where it can still be repaired
            out.append(f"part {n} repeats an earlier reveal")
        seen.append(reveal)
        if bool(str(p.get("cliffhanger") or "").strip()) == last:
            out.append("the finale must not have a cliffhanger" if last else f"part {n} needs a cliffhanger")
        if genre in RULES["always_ask"] and "?" not in str(p.get("question") or ""):
            out.append(f"part {n} needs a question that lets viewers predict, find the clue or judge the decision")
        asked = " ".join(str(p.get(k) or "") for k in ("question", "cliffhanger", "hook"))
        if _found(asked, "false_control"):
            out.append(f"part {n}: comments do not decide the next part; ask for a prediction instead")
        if _found(asked, "bait"):
            out.append(f"part {n}: no like, share or follow requests")
    return out


def same_idea(a, b):
    "0 to 1: how much of the shorter idea is also in the other one"
    stop = set("the a an of and to in is his her who that with for on by from at it as he she was has are be एक का की के है में से और ने को पर".split())
    x, y = ({w.lower() for w in words(t)} - stop for t in (a, b))
    return len(x & y) / max(1, min(len(x), len(y))) if min(len(x), len(y)) >= 4 else 0.0
