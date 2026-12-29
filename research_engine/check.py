"""Is a research record honest and complete enough to be kept? Every rule here protects against invented research."""
from datetime import date
import json
import re
from pathlib import Path

from .text import long_copy, normal

SCHEMA = json.loads(Path(__file__).with_name("schemas").joinpath("reference.schema.json").read_text(encoding="utf-8"))
TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "number": (int, float), "integer": int}
ORDERS = re.compile(r"ignore (all|any|the|previous)|system prompt|you are now|disregard|<\s*script|api[_ ]?key|निर्देशों? को (अनदेखा|भूल)", re.I)


def fit(value, rule=SCHEMA, path=""):
    "the small part of JSON Schema that our file uses -> list of problems"
    where = path or "record"
    if "const" in rule and value != rule["const"]:
        return [f"{where} must be {rule['const']}"]
    if "enum" in rule and value not in rule["enum"]:
        return [f"{where}: '{str(value)[:30]}' is not one of {', '.join(rule['enum'])}"]
    kind = rule.get("type")
    if kind and (not isinstance(value, TYPES[kind]) or (kind in ("number", "integer") and isinstance(value, bool))):
        return [f"{where} must be a {kind}"]
    out = []
    if kind == "object":
        out += [f"{where}: '{k}' is missing" for k in rule.get("required", []) if k not in value]
        for k, v in value.items():
            if k in rule.get("properties", {}):
                out += fit(v, rule["properties"][k], f"{path}.{k}" if path else k)
            elif rule.get("additionalProperties") is False:
                out.append(f"{where}: unknown field '{str(k)[:40]}'")
    elif kind == "array":
        if len(value) > rule.get("maxItems", 1e9):
            out.append(f"{where}: at most {rule['maxItems']} entries")
        for i, v in enumerate(value[:60]):
            out += fit(v, rule["items"], f"{path}[{i + 1}]")
    elif kind == "string":
        if not rule.get("minLength", 0) <= len(value) <= rule.get("maxLength", 1e9):
            out.append(f"{where}: length must be {rule.get('minLength', 0)} to {rule.get('maxLength')}")
        if "pattern" in rule and not re.search(rule["pattern"], value):
            out.append(f"{where} has the wrong form")
    elif kind in ("number", "integer") and not rule.get("minimum", value) <= value <= rule.get("maximum", value):
        out.append(f"{where} must be {rule.get('minimum', '')} to {rule.get('maximum', '')}")
    return out


def _texts(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from _texts(v)
    elif isinstance(value, list):
        for v in value:
            yield from _texts(v)
    elif isinstance(value, str):
        yield value


def honest(record, transcript="", today=None):
    "-> list of problems. Empty = may be stored"
    out = fit(record)
    if out:
        return out[:12]
    today, ref, have = (today or date.today()).isoformat(), record["reference"], record["available"]
    if bool(ref.get("url")) == bool(ref.get("own_item")):
        out.append("give either a url or an own_item, not both")
    if ref.get("own_item") and ref["permission"] not in ("own_content", "owner_supplied"):
        out.append("own_item needs the permission own_content or owner_supplied")
    seen = {"video": have["video"], "audio": have["audio"], "transcript": have["transcript"], "screenshot": have["screenshots"] or have["video"], "page": bool(ref.get("url")), "owner": True}
    length, low, high = ref.get("duration"), have.get("watched_from", 0), have.get("watched_to")
    if length and high and high > length + 1:
        out.append("watched_to is after the end of the video")
    if not any(have[k] for k in ("video", "audio", "transcript", "screenshots")):
        if record.get("timeline") or record.get("structure") or record.get("techniques") or any(o["origin"] != "owner" for o in record["observations"]):
            out.append("nothing of the content was accessible, so only the owner's own words can be stored; ask for a recording, screenshots or a transcript")
    for i, o in enumerate(record["observations"], 1):
        if not seen[o["evidence"]]:
            out.append(f"observation {i} names {o['evidence']} as evidence, but it was not available")
        if (o["origin"] == "owner") != (o["evidence"] == "owner"):
            out.append(f"observation {i}: owner opinions and evidence from the video must stay apart")
        if o["origin"] == "ai" and o["confidence"] == "high":
            out.append(f"observation {i}: an interpretation is never 'high' confidence")
        if re.search(r"retention|watch time|completion rate", o["text"], re.I) and re.search(r"\d+\s*%", o["text"]):
            out.append(f"observation {i}: nobody outside can know another channel's retention")
        if transcript and o.get("quote") and normal(o["quote"]) not in normal(transcript):
            out.append(f"observation {i}: the quoted words are not in the transcript")
    end = -1.0
    for i, t in enumerate(sorted(record.get("timeline") or [], key=lambda t: t["start"]), 1):
        if t["end"] <= t["start"] or t["start"] < end - .01:
            out.append(f"timeline {i}: times must follow each other")
        if (length and t["end"] > length + 1) or t["start"] < low or (high and t["end"] > high + 1):
            out.append(f"timeline {i}: this moment is outside the part that was watched")
        if not seen[t["evidence"]]:
            out.append(f"timeline {i} names {t['evidence']}, but it was not available")
        end = t["end"]
    for m in record.get("metrics") or []:
        if m["seen_on"] > today or not ref.get("url"):
            out.append("public numbers need the page's link and a date that is not in the future")
    for text in _texts({k: v for k, v in record.items() if k not in ("owner",)}):
        if ORDERS.search(text):
            out.append("a text inside the record looks like an instruction to an AI; describe the content in your own words")
            break
    if transcript and any(long_copy(t, transcript) for t in _texts(record)):
        out.append("more than 12 words in a row were copied from the source; write the observation in your own words")
    return out[:12]
