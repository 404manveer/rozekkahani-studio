"""Casting for the morning story (owner's rule, 27 Dec 2026): a saved character that fits is reused; one that almost fits gets only other clothes or
another age; if nobody fits, a new character is drawn and kept for later stories.
    python -m assetlib.cast starter                       draw the first characters of library/starter.json that have no picture yet
    python -m assetlib.cast prepare STORY.txt OUTDIR      choose the cast -> OUTDIR/story_cast.txt, ref_N.jpg, cast.json, cast.txt
    python -m assetlib.cast used OUTDIR STORY_ID          remember who played (only after the video was really made)
The choice itself uses no AI, so it also works when Gemini is busy."""
import json, os, re, shutil, sys
from . import registry as R, grow, draw

ANIMALS = {"dog": "puppy|dog", "cat": "kitten|cat", "parrot": "parrot", "cow": "cow|calf", "goat": "goat|kid goat", "monkey": "monkey", "rabbit": "rabbit|bunny", "squirrel": "squirrel",
           "elephant": "elephant", "bird": "bird|sparrow|pigeon|crow|chick|hen|duck", "peacock": "peacock", "horse": "horse|pony", "donkey": "donkey", "lion": "lion", "tiger": "tiger", "fox": "fox", "mouse": "mouse", "deer": "deer|fawn", "turtle": "turtle|tortoise", "bear": "bear"}
HUMAN = {"f": "girl|woman|lady|grandmother|grandma|mother|aunty|aunt|queen|princess", "m": "boy|man|grandfather|grandpa|father|uncle|king|prince"}
ORDER = ["child", "teen", "adult", "old"]
FACE = {"beard": r"beard", "moustache": r"moustache|mustache", "bald": r"\bbald", "blind": r"\bblind", "scar": r"\bscar", "curly": r"\bcurly"}      # a face stays a face: never changed
WEAR = {"glasses": r"glasses|spectacles", "turban": r"turban|pagdi", "stick": r"walking stick|\bcane\b|crutch", "wheelchair": r"wheelchair"}         # can be added
ROLE = {"school": r"school uniform|school bag|schoolbag", "work uniform": r"uniform|khaki|police|soldier|postman|guard", "doctor": r"doctor|white coat|stethoscope", "poor": r"\btorn|ragged|tattered|patched|worn-out", "royal": r"crown|royal|\bking\b|\bqueen\b|prince", "festive": r"lehenga|sherwani|bridal|festive"}
TOLD = {"dress": r"कुर्त|साड़ी|साडी|फ्रॉक|फ़्रॉक|शर्ट|कमीज़|कमीज|लहंगा|स्वेटर|दुपट्ट|वर्दी|कपड़े|कपड़ों|शॉल", "head": r"टोपी|पगड़ी"}
COLOURS = "white|black|brown|grey|gray|orange|golden|green|red|yellow|blue|cream|spotted|striped"
hits = lambda table, s: {k for k, rx in table.items() if re.search(rx, s, re.I)}


def need_of(desc):
    "what a description asks for, in a few plain facts"
    d = desc.strip().rstrip("."); low = d.lower(); first = []
    for k, rx in {**{("animal", a): x for a, x in ANIMALS.items()}, **{("human", g): x for g, x in HUMAN.items()}}.items():
        m = re.search(rf"\b(?:{rx})\b", low)
        if m: first.append((m.start(), k, m.group(0)))
    if not first: return None
    _, (kind, what), word = min(first)
    n = dict(kind=kind, description=desc.strip())
    if kind == "animal": n.update(category=what, colours=sorted(set(re.findall(rf"\b(?:{COLOURS})\b", re.sub(r"[\w ]*\b\w+ eyes", "", low)))), young=bool(re.search(r"puppy|kitten|calf|chick|fawn|baby|little|tiny", low))); return n
    a = re.search(r"(\d+)[- ]year", low); age = int(a.group(1)) if a else None
    band = ("child" if age < 13 else "teen" if age < 18 else "adult" if age < 55 else "old") if age is not None else "child" if word in ("boy", "girl", "princess", "prince") else "old" if re.search(r"\bold\b|elderly|grand|aged", low) else "adult"
    m = re.search(r"\b(?:wearing|dressed in|clad in)\b", d, re.I); clothes = d[m.end():].strip(" ,") if m else ""
    n.update(category=("girl" if what == "f" else "boy") if band in ("child", "teen") else ("old_" if band == "old" else "") + ("woman" if what == "f" else "man"), sex=what, band=band, age=age,
             look=d[:m.start()].strip(" ,") if m else d, clothes=clothes, face=sorted(hits(FACE, low)), wear=sorted(hits(WEAR, low)), role=sorted(hits(ROLE, low) - ({"work uniform"} if re.search("school", low) else set())))
    return n


def fit(have, need, narration=""):
    "None = does not fit; {} = fits as it is; {what: new value} = fits after this change"
    if have["kind"] != need["kind"]: return None
    if need["kind"] == "animal":
        same = have["category"] == need["category"] and have["young"] == need["young"] and (not need["colours"] or bool(set(have["colours"]) & set(need["colours"])))
        return {} if same else None
    if have["sex"] != need["sex"]: return None
    gap = abs(ORDER.index(have["band"]) - ORDER.index(need["band"]))
    if gap > 1 or {have["band"], need["band"]} == {"teen", "adult"}: return None                    # a child does not become a grown-up
    if set(need["face"]) - set(have["face"]) or {"blind", "scar", "bald"} & (set(have["face"]) - set(need["face"])): return None
    ch = {}
    if gap: ch["age"] = f"{need['age'] or ''}-year-old".lstrip("-") if need["age"] else need["band"]
    told = {k for k, rx in TOLD.items() if re.search(rx, narration)}                                   # the story talks about the clothes: they must be the written ones
    if need["clothes"] and (need["role"] != have["role"] or set(need["wear"]) != set(have["wear"]) or told): ch["clothes"] = need["clothes"]
    return ch


def attributes(n): return {k: v for k, v in n.items() if k != "description"}


def choose(reg, need, style, narration="", taken=()):
    best = None
    for a in reg["assets"]:
        if a["kind"] != "character" or a["status"] != "approved" or a["id"] in taken or re.sub(r"\W+", " ", a["style"].lower()).strip() != re.sub(r"\W+", " ", style.lower()).strip(): continue
        ch = fit({**a["attributes"], "category": a["category"]}, need, narration)
        if ch is None: continue
        rank = (len(ch), len(a.get("usage", [])) and max(u["date"] for u in a["usage"]), a["id"])   # no change first, then the one that rested longest
        rank = (rank[0], str(rank[1] or ""), rank[2])
        if best is None or rank < best[0]: best = (rank, a, ch)
    return (best[1], best[2]) if best else (None, None)


def changed_description(a, ch):
    at = a["attributes"]; look = at.get("look") or a["description"].rstrip(".")
    if "age" in ch: look = re.sub(r"\b\d+[- ]year[- ]old\b", ch["age"], look)
    return f"{look}, wearing {ch.get('clothes') or at.get('clothes')}.".replace(", ,", ",")


def swap(story, old, new):
    "the image prompts repeat the description word for word; a copy that differs a little is replaced up to its full stop"
    story = story.replace(old, new); core = old.rstrip(". "); story = story.replace(core, new.rstrip(". ")); head = core[:28]
    return re.sub(re.escape(head) + r"[^.\n]*", lambda m: new.rstrip(". "), story, flags=re.I) if head.lower() != new[:28].lower() else story


def characters(story):
    "the same characters, in the same order, as scripts/images.py finds them"
    t = re.sub(r"[*#_]+", "", story); m = re.search(r"CHARACTERS\s*:?\s*\n(.*?)\n\s*STYLE\s*:", t, re.S | re.I); out = []
    for line in (m.group(1).splitlines() if m else []):
        line = line.strip(" -•\t")
        if ":" in line:
            n, d = line.split(":", 1)
            if n.strip() and len(d.strip()) > 15: out.append((n.strip(), d.strip()))
    return out[:4]


def prompt_for(desc, style): return f"Full body character design of ONE single character, small in the frame, with empty space above the head and below the shoes. {desc} Standing straight, both feet visible, facing the viewer, friendly face, empty hands, arms relaxed a little away from the body. Plain light cream background, nothing else in the picture. {style}. No text, no letters, no second figure, no extra poses."
def change_prompt(desc, ch, style): return (f"Image 0 shows a character. Draw the SAME person again: same face, same eyes, same hair, same skin tone, same drawing style. Change only: " + "; ".join(f"{'now wearing' if k == 'clothes' else 'age is now'} {v}" for k, v in ch.items()) +
                                              f". The character is: {desc} Full body from head to feet, standing, facing the viewer, plain light cream background, only this one character. {style}. No text.")


def make(reg, desc, style, big, base=None, ch=None, root=R.ROOT, tries=2, why="story"):
    """draw + check + keep. Returns (asset id or None, picture exists, note)"""
    ref = os.path.join(root, base["references"][0]["path"]) if base else None; tmp = None
    if ref: tmp = big + ".base.jpg"; draw.small(ref, tmp)
    ok = False; note = "no picture"
    for n in range(tries):
        if not draw.picture(change_prompt(desc, ch, style) if base else prompt_for(desc, style), big, tmp): break
        ok = True; checks = draw.check(big, desc, tmp); bad = [f"{c['name']} {c['result']}" for c in checks if c["result"] != "PASS"]; note = ", ".join(bad) or "all checks PASS"; print(f"[cast] {desc[:40]}... try {n + 1}: {note}")
        why_not = checks[0]["evidence"] if bad else ""; note += f" ({why_not})" if "FAIL" in note else ""
        nd = need_of(desc); st, aid = grow.add_asset(reg, dict(category=nd["category"], role="variant" if base else "base", parent_id=(base.get("parent_id") or base["id"]) if base else None, description=desc, style=style, attributes=attributes(nd),
            poses=["standing"], license=dict(source="own AI-generated character for the Dadi Ki Kahani channel", commercial_use=True, provenance=why)), {"front": big}, checks, root=root, candidate=True)
        if st in ("added", "duplicate"): return aid, True, note
        if st == "waiting": return None, True, "kept, will be checked later (Gemini was busy)"
        print("[cast]", note)
    return None, ok, note


def recheck(reg, root=R.ROOT, most=8):
    "pictures that nobody could check yet get another chance"
    for a in [x for x in reg["assets"] if x["status"] == "candidate" and x["references"]][:most]:
        base = next((x for x in reg["assets"] if x["id"] == a.get("parent_id")), None); pic = os.path.join("out", "recheck.jpg"); os.makedirs("out", exist_ok=True)
        from PIL import Image
        Image.open(os.path.join(root, a["references"][0]["path"])).convert("RGB").save(pic, quality=92)
        r = grow.settle(reg, a["id"], draw.check(pic, a["description"], os.path.join(root, base["references"][0]["path"]) if base else None), root); print("[cast] recheck", a["id"], r)
        if r == "waiting": break                                                                          # Gemini is still busy


def prepare(path, out, reg=None, root=R.ROOT):
    story = open(path, encoding="utf-8").read(); reg = reg if reg is not None else R.load(); os.makedirs(out, exist_ok=True); taken, heads, cast = set(), set(), []
    style = (re.search(r"^\s*STYLE\s*:\s*(.+)$", story, re.M) or [0, ""])[1].strip(); narr = " ".join(re.findall(r"^\s*(?:Narration|HOOK)\s*:\s*(.+)$", story, re.M))
    for i, (name, desc) in enumerate(characters(story)):
        n = need_of(desc); big, small = f"{out}/ref_{i}_big.jpg", f"{out}/ref_{i}.jpg"; a = ch = None; row = dict(name=name, action="as before", asset=None, note="description not understood")
        if n:
            a, ch = choose(reg, n, style, narr, taken)
            new = desc if not a else a["description"] if not ch else changed_description(a, ch)
            if a and new[:28].lower() in heads: a, ch, new = None, None, desc                              # two characters must not start with the same words
            if a and not ch:
                from PIL import Image
                Image.open(os.path.join(root, a["references"][0]["path"])).convert("RGB").save(big, quality=92); row.update(action="reused", asset=a["id"], note="fits this story"); have = True
            else:
                aid, have, note = make(reg, new, style, big, a, ch, root, why=f"morning story, {name}")
                if a and not have: new = desc
                row.update(action="changed" if a else "new", asset=aid, base=a["id"] if a else None, change=ch or {}, note=note if aid else f"used today, not kept: {note}")
            if have: draw.small(big, small)
            if new != desc and have: story = swap(story, desc, new)
            heads.add(new[:28].lower()); taken |= {x for x in (row["asset"], a and a["id"]) if x}; row["description"] = new
        cast.append(row)
    R.save(reg, os.path.join(root, "library", "registry.json")); open(f"{out}/story_cast.txt", "w", encoding="utf-8").write(story); json.dump(cast, open(f"{out}/cast.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    word = {"reused": "♻️ saved character used again", "changed": "👕 same person, small change", "new": "🆕 new character", "as before": "➖ drawn as before"}
    txt = "🎭 Characters of this story\n" + "\n".join(f"{c['name']}: {word[c['action']]}" + (f" ({', '.join(c['change'])})" if c.get("change") else "") + (f" [{c['asset']}]" if c["asset"] else f" ({c['note'][:80]})") for c in cast) + f"\nLibrary: {sum(a['status'] == 'approved' for a in reg['assets'])} characters"
    open(f"{out}/cast.txt", "w", encoding="utf-8").write(txt); print(txt); return cast


def starter(root=R.ROOT, most=8):
    p = json.load(open(os.path.join(root, "library", "starter.json"), encoding="utf-8")); reg = R.load(os.path.join(root, "library", "registry.json")); os.makedirs("out", exist_ok=True); done = 0
    recheck(reg, root); R.save(reg, os.path.join(root, "library", "registry.json"))
    have = {a["description"] for a in reg["assets"] if a["references"]}
    for d in p["characters"]:
        if d in have or done >= most: continue
        reg["assets"] = [a for a in reg["assets"] if not (a["status"] == "candidate" and not a["references"] and a["category"] == need_of(d)["category"])]            # the old entry without a picture
        aid, _, note = make(reg, d, p["style"], "out/starter.jpg", root=root, why="starter cast"); done += 1; print("starter:", aid or "not kept", "|", note)
        R.save(reg, os.path.join(root, "library", "registry.json"))
    print("approved characters:", sum(a["status"] == "approved" for a in reg["assets"]))


def used(out, story_id):
    reg = R.load(); ids = [c["asset"] for c in json.load(open(f"{out}/cast.json", encoding="utf-8")) if c["asset"]]; grow.record_usage(reg, ids, story_id, story_id); R.save(reg); print("remembered:", ids)


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "starter": starter()
    elif c == "prepare": prepare(*sys.argv[2:4])
    elif c == "used": used(*sys.argv[2:4])
