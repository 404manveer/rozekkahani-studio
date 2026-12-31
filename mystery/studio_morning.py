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


def spoken_lines(text):
    """Group short sentences and split long ones using only source words."""
    lines, _ = E.lines_of(text)
    out, current = [], []
    for line in lines:
        for start in range(0, len(line.split()), 12):
            chunk = line.split()[start:start+12]
            if current and len(current) + len(chunk) > 12:
                out.append(" ".join(current))
                current = []
            current += chunk
    if current:
        out.append(" ".join(current))
    return out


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


def repair_hint(error):
    """Fixed correction for a rejected response, never the raw provider output."""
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
        out += ["", f"SHOT {i}", f"Narration: {shot['narration']}", f"Image prompt: {shot['image_prompt']}"]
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
        if any(not 1 <= len(x["narration"].split()) <= 12 for x in shots):
            return [("MORNING-003", "line length")]
        if not script["hook"] or not spoken.startswith(script["hook"]) or len(R.words(script["hook"])) > 12:
            return [("MORNING-004", "opening does not match the script")]
        if R._found(spoken, "moral_phrases") or any(w.lower() in spoken.lower() for w in R.scene.UNSAFE):
            return [("MORNING-005", "unsafe or forced moral language")]
        if len(script["characters"]) > 3 or not script["characters"]:
            return [("MORNING-006", "cast size")]
        if R.seconds(len(R.words(spoken)), len(shots)) > 90:
            return [("MORNING-007", "approved episode is too long for the morning renderer")]
        plan = build(to_text(script))
        fails, warns = check(plan)
        if any("UNVERIFIED" in msg for _, msg in warns):
            return [("MORNING-008", "Director schema validation unavailable")]
        return [("MORNING-008", f"Director gate failed at shot {n}") for n, _ in fails]
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        return [("MORNING-001", "malformed morning script")]


def write(studio, s, p, wish=""):
    identity = s.get("visual_cast")
    system = """You are the visual director for a child-safe Hindi cartoon. Use exactly the supplied
numbered narration, character identities and plot facts. Draw the visible clue and stakes in the first
ten seconds. Use one readable pose/action per shot, warm lighting and consistent characters.
Do not write or change narration. No scary imagery. Return only JSON:
{"characters":{"cast_name":"English identity description including age, face, hair, clothes"},
"shots":[{"n":1,"size":"wide shot|medium shot|close-up|object shot","characters":["cast_name"],
"angle":"eye level","action":"English visible action, expressions, object, location",
"lighting":"warm light"}]}. Every input number appears once. Use no new characters or facts.
If a character does not appear in a shot, do not list them.
The characters object must have EXACTLY the keys in required_character_keys. If locked_identity exists,
copy it verbatim. The shots array must have exactly expected_shot_count entries, in the supplied order.
Use a single allowed size (not a list or the literal choices joined by pipes). Only the listed characters
are present in the image. Every action must depict that numbered narration, not a different event.
Vary framing where possible; the compiler can vary repeated framing without changing action or cast."""
    narration = list(enumerate(spoken_lines(p["text"]), 1))
    user = json.dumps(dict(cast=s["cast"], required_character_keys=list(s["cast"]),
                           locked_identity=identity, expected_shot_count=len(narration),
                           narration=narration, wish=wish), ensure_ascii=False)
    script, writer = studio.ask_writer(s, (system, user, lambda data: compile_episode(s, p, data, identity), 4200),
                                      warmth=.3, judged=False, repair_hint=repair_hint)
    s["visual_cast"] = script["characters"]
    return dict(part=p["part"], script=script, writer=writer, tries=1)
