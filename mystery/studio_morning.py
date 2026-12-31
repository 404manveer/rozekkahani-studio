"""Compile reviewed morning episodes for the existing Director/illustration renderer.

Visual direction may be generated. The narration comes directly from the approved
episode, in order. No second writer can silently replace it.
"""
import json
import re

from . import studio_rules as R, studio_episodes as E
from .story_studio import Hold, Malformed

STYLE = "warm 2D Indian storybook illustration, soft lighting, vertical 9:16"
FORMAT = "morning-v1"
SIZES = ("wide shot", "medium shot", "close-up", "object shot")


spoken_lines = E.spoken_lines

def line(value, minimum=1, maximum=500):
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum or len(value.splitlines()) != 1:
        raise Malformed("invalid single-line visual field")
    return value.strip()


def camera_size(size, previous, names):
    """Vary the camera only; do not add a character, object, or action."""
    if size != previous:
        return size
    if size == "wide shot":
        return "medium shot"
    if size == "medium shot":
        return "wide shot"
    if size == "object shot":
        return "close-up"
    return "medium shot" if names else "object shot"


def visual_requirements(text, number):
    """Expose the same lexical contract as Gate 1, not a competing set of rules."""
    from director.validate_plan import LEX
    requirements = [dict(id=c["id"], show=c["visual"], prompt_terms=c["prompt_any"])
                    for c in LEX["concepts"] if any(w in text for w in c["in_narration"])]
    if any(w in text for w in ("ग़ायब", "गायब", "missing")):
        requirements.append(dict(id="missing_with_cast", show="If people appear, show what remains and its empty place.",
                                 prompt_terms=["empty space", "lone", "single", "alone"]))
    return dict(n=number, required=requirements)


DIRECTOR_REPAIRS = {
    "MISSING": "Show the remaining object and empty space; use a listed missing-object term when a character is present.",
    "IDENTITY": "Use only the declared shot cast; do not alter locked character descriptions.",
    "ANIMATION": "Describe one readable, physically consistent pose/action; sleeping characters only breathe.",
    "SCHEMA": "Return complete single-line visual fields and a valid nonempty cast registry.",
    "TRANSITION": "Use distinct visual framings and one clear action per shot.",
    "OTHER": "Check all required visual concepts, exact shot cast and complete visual fields.",
    "UNVERIFIED": "The schema dependency must be installed; changing story text cannot fix it.",
}


def director_failure(number, msg):
    """Fixed rule codes only; no raw prompt, narration, name or schema value."""
    from director.validate_plan import LEX
    for c in LEX["concepts"]:
        if msg.startswith("narration mentions " + c["id"] + " but "):
            return (number, "CONCEPT-" + c["id"].upper())
    if msg.startswith("narration says something is missing"):
        code = "MISSING"
    elif "identity description is not copied word-for-word" in msg:
        code = "IDENTITY"
    elif "preset" in msg or "is asleep but" in msg or "animated with no story_reason" in msg:
        code = "ANIMATION"
    elif number == "plan" and (":" in msg):
        code = "SCHEMA"
    elif "transition" in msg:
        code = "TRANSITION"
    else:
        code = "OTHER"
    return (number, code)


class DirectorPlanMalformed(Malformed):
    def __init__(self, wrong):
        self.wrong = wrong
        # The provider ledger clips errors at 120 characters. Keep a compact, safe summary.
        super().__init__("morning plan failed: " + ", ".join(
            f"{code}/{detail}" if code == "MORNING-008" else code for code, detail in wrong[:2]))


def director_correction(error):
    from director.validate_plan import LEX
    concepts = {"CONCEPT-" + c["id"].upper(): c for c in LEX["concepts"]}
    out = []
    for _, detail in error.wrong:
        if not re.fullmatch(r"(?:[1-9][0-9]*|plan):[A-Z0-9_-]+", detail):
            continue
        number, code = detail.split(":", 1)
        if code in concepts:
            c = concepts[code]
            hint = "Show " + c["visual"] + "; include an applicable exact term: " + ", ".join(c["prompt_any"])
        else:
            hint = DIRECTOR_REPAIRS.get(code, DIRECTOR_REPAIRS["OTHER"])
        out.append(f"Shot {number}: {hint}")
    return " ".join(out) or DIRECTOR_REPAIRS["OTHER"]


def repair_hint(error):
    """Fixed correction for a rejected response, never the raw provider output."""
    if isinstance(error, DirectorPlanMalformed):
        return director_correction(error)
    return {
        "visual identity must match the approved cast": "Return precisely the required_character_keys, no missing or additional keys.",
        "visual identity changed across episodes": "Copy locked_identity word for word.",
        "one visual direction per numbered spoken line": "Return exactly expected_shot_count shots, with each supplied number once in order.",
        "visual directions must be in order": "Number shots consecutively using the supplied input numbers, beginning at 1.",
        "unknown framing or character": "Use one permitted size value, and only the approved character keys.",
        "invalid single-line visual field": "Supply all action, angle, lighting and character description fields as nonempty single-line strings.",
    }.get(str(error), "Return a complete JSON object conforming to the stated format; preserve the exact numbered input.")


def compile_episode(s, p, response, identity=None):
    if not isinstance(response, dict):
        raise Malformed("visual direction must be an object")
    raw = response.get("characters")
    if not isinstance(raw, dict) or set(raw) != set(s["cast"]) or not 1 <= len(raw) <= 3:
        raise Malformed("visual identity must match the approved cast")
    characters = {n: line(v, 20, 200) for n, v in raw.items()}
    if identity is not None and characters != identity:
        raise Malformed("visual identity changed across episodes")
    if not all(re.fullmatch("[a-z_]{2,20}", n) and n.strip("_") for n in characters) or len({n.replace("_", "") for n in characters}) != len(characters):
        raise Malformed("character names must be simple latin identifiers")
    narration = spoken_lines(p["text"])
    if " ".join(" ".join(narration).split()) != " ".join(p["text"].split()):
        raise Malformed("episode narration is incomplete")
    rows = response.get("shots")
    if not isinstance(rows, list) or len(rows) != len(narration):
        raise Malformed("one visual direction per numbered spoken line")
    shots = []
    for i, (row, text) in enumerate(zip(rows, narration), 1):
        if not isinstance(row, dict) or type(row.get("n")) is not int or row["n"] != i:
            raise Malformed("visual directions must be in order")
        size, names = row.get("size"), row.get("characters")
        if size not in SIZES or not isinstance(names, list) or any(n not in characters for n in names) or len(set(names)) != len(names):
            raise Malformed("unknown framing or character")
        size = camera_size(size, shots[-1]["size"] if shots else None, names)
        action = line(row.get("action"), 8)
        lighting = line(row.get("lighting"), 3, 100)
        angle = line(row.get("angle"), 3, 50)
        desc = ", ".join(f"{n}: {characters[n]}" for n in names)
        prompt = ", ".join(v for v in (size, angle, desc, action, lighting, STYLE, "no text, no letters, no logos") if v)
        shots.append(dict(n=i, narration=text, size=size, characters=names, action=action, image_prompt=prompt))
    script = dict(format=FORMAT, genre=s["genre"], title=line(p["title"], 1, 120), series_title=line(s["title"], 1, 120),
                  series=dict(id=s["id"], part=p["part"], of=len(s["parts"])), characters=characters,
                  hook=(R.sentences(p["text"]) or [""])[0], caption="#DadiKiKahani", shots=shots)
    wrong = problems(script, p["text"])
    if wrong:
        if all(code == "MORNING-008" for code, _ in wrong):
            raise DirectorPlanMalformed(wrong)
        raise Malformed("morning plan failed: " + ", ".join(x[0] for x in wrong[:5]))
    return script


def to_text(script):
    """Legacy Director input; marker prevents the engine speaking the hook twice."""
    title = script["title"]
    if script["series"]["of"] > 1:
        title = f"{script['series_title']} | Part {script['series']['part']}/{script['series']['of']}"
    out = [f"TITLE: {title}", f"HOOK: {script['hook']}", "HOOK_IN_NARRATION: yes", "CHARACTERS:"]
    out += [f"{n}: {v}" for n, v in script["characters"].items()]
    out += [f"STYLE: {STYLE}"]
    for i, shot in enumerate(script["shots"], 1):
        out += ["", f"SHOT {i}", f"Narration: {shot['narration']}", "Shot cast: " + ", ".join(shot["characters"]), f"Image prompt: {shot['image_prompt']}"]
    out += ["", "CAPTION: #DadiKiKahani"]
    return "\n".join(out) + "\n"


def problems(script, approved):
    """Fail closed if source text, camera directions or Director checks are wrong."""
    from director.plan import build
    from director.validate_plan import check
    try:
        if script.get("format") != FORMAT or R.TYPES[script["genre"]]["slot"] != "morning":
            return [("MORNING-001", "wrong script format or genre")]
        shots = script["shots"]
        spoken = " ".join(x["narration"] for x in shots)
        if not shots or " ".join(spoken.split()) != " ".join(approved.split()):
            return [("MORNING-002", "spoken text differs from approved episode")]
        if any(not 1 <= len(x["narration"].split()) <= R.RULES["visual_pacing"]["morning_max_words_per_clip"] for x in shots):
            return [("MORNING-003", "visual clip exceeds renderer capacity; resegment unchanged text")]
        if not script["hook"] or not " ".join(spoken.split()).startswith(" ".join(script["hook"].split())):
            return [("MORNING-004", "opening does not match the script")]
        if R._found(spoken, "moral_phrases") or any(w.lower() in spoken.lower() for w in R.scene.UNSAFE):
            return [("MORNING-005", "unsafe or forced moral language")]
        if len(script["characters"]) > 3 or not script["characters"]:
            return [("MORNING-006", "cast size")]
        if not E.morning_fits(approved):
            return [("MORNING-007", "approved episode is too long for the morning renderer")]
        plan = build(to_text(script))
        fails, warns = check(plan)
        if any("UNVERIFIED" in msg for _, msg in warns):
            return [("MORNING-008", "plan:UNVERIFIED")]
        return [("MORNING-008", f"{n}:{code}") for n, code in (director_failure(n, msg) for n, msg in fails)]
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        return [("MORNING-001", "malformed morning script")]


def write(studio, s, p, wish=""):
    if not E.morning_fits(p["text"]):
        s["hold_kind"] = "episode_fit"
        raise Hold("approved morning episode exceeds renderer duration or narration clip limit; replan before generating any pictures")
    identity = s.get("visual_cast")
    system = """You are the visual director for a child-safe Hindi cartoon. Use exactly the supplied
numbered narration, character identities and plot facts. Draw the visible clue and stakes in the first
ten seconds. Use one readable pose/action per shot, warm lighting and consistent characters.
Do not write or change narration. Numbered inputs are visual clip spans, not separate grammatical sentences. Let an ongoing thought continue naturally across its shots. Select meaningful new visual action, reaction or object detail, not arbitrary cuts. No scary imagery. Return only JSON:
{"characters":{"cast_name":"English identity description including age, face, hair, clothes"},
"shots":[{"n":1,"size":"wide shot|medium shot|close-up|object shot","characters":["cast_name"],
"angle":"eye level","action":"English visible action, expressions, object, location",
"lighting":"warm light"}]}. Every input number appears once. Use no new characters or facts.
If a character does not appear in a shot, do not list them.
The characters object must have EXACTLY the keys in required_character_keys. If locked_identity exists,
copy it verbatim. The shots array must have exactly expected_shot_count entries, in the supplied order.
Use a single allowed size (not a list or the literal choices joined by pipes). Only the listed characters
are present in the image. Every action must depict that numbered narration, not a different event.
Vary framing where possible; the compiler can vary repeated framing without changing action or cast.
For each numbered row obey director_requirements: describe the actual visible object/time/place in
action or lighting and use at least one of its exact listed English prompt_terms where applicable.
These are mandatory Gate 1 checks, not optional decoration. Do not add unrelated objects.
If something is missing, show what remains and the empty place; prefer an object shot."""
    narration = list(enumerate(spoken_lines(p["text"]), 1))
    requirements = [visual_requirements(t, n) for n, t in narration]
    user = json.dumps(dict(cast=s["cast"], required_character_keys=list(s["cast"]),
                           locked_identity=identity, expected_shot_count=len(narration),
                           narration=narration, director_requirements=[r for r in requirements if r["required"]], wish=wish), ensure_ascii=False)
    script, writer = studio.ask_writer(s, (system, user, lambda data: compile_episode(s, p, data, identity), 4200),
                                      warmth=.3, judged=False, repair_hint=repair_hint)
    s["visual_cast"] = script["characters"]
    return dict(part=p["part"], script=script, writer=writer, tries=1)
