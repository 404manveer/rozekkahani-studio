"""Director: story text (our SHOT / Narration / Image prompt format) -> a machine-readable shot plan.
Deterministic: the same story always gives the same plan, with no AI call, so it works when free Gemini is busy.
    python -m director.plan story.txt out/plan.json
Reads skills/video-director/presets/*.json and director/lexicon.json."""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
PRE = os.path.join(ROOT, "skills", "video-director", "presets")
def _j(p): return json.load(open(p, encoding="utf-8"))
LEX = _j(os.path.join(HERE, "lexicon.json")); MOVES = _j(os.path.join(PRE, "character-movements.json"))
CAM = _j(os.path.join(PRE, "camera-movements.json")); TRANS = _j(os.path.join(PRE, "transitions.json"))
SIZES = [("extreme close-up", "extreme-close-up"), ("close-up of an object", "object"), ("object shot", "object"), ("close-up", "close-up"), ("medium shot", "medium"),
         ("wide shot", "wide"), ("establishing", "wide"), ("medium", "medium"), ("wide", "wide")]
LIGHT_WORDS = ["morning light", "moonlight", "moonlit", "golden", "evening light", "sunrise", "sunset", "soft light", "warm light", "bright", "candle", "lamp", "midnight", "dawn", "daylight"]
def words(s): return len(re.findall(r"[\w\u0900-\u097F]+", s))
def parse_story(txt):
    t = re.sub(r"[*#_]+", "", txt)
    g = lambda k: (re.search(rf"^\s*{k}\s*:\s*(.+)$", t, re.M | re.I) or [None, ""])[1].strip()
    chars = {}
    m = re.search(r"CHARACTERS\s*:?\s*\n(.*?)\n\s*(?:STYLE|CONTINUITY)\s*:", t, re.S | re.I)
    for line in (m.group(1).splitlines() if m else []):
        line = line.strip(" -•\t")
        if ":" in line and len(line.split(":", 1)[1].strip()) > 15:
            n, d = line.split(":", 1); chars[n.strip()] = d.strip()
    cont = {}
    m = re.search(r"CONTINUITY\s*:?\s*\n(.*?)(?:\n\s*\n|\n\s*SHOT\s*\d)", t, re.S | re.I)
    for line in (m.group(1).splitlines() if m else []):
        line = line.strip(" -•\t")
        if ":" in line: k, v = line.split(":", 1); cont[k.strip()] = v.strip()
    shots = []
    for blk in re.split(r"^\s*SHOT\s*\d+\s*$", t, flags=re.M | re.I)[1:]:
        n = re.search(r"^\s*Narration\s*:\s*(.+)$", blk, re.M | re.I); p = re.search(r"^\s*Image prompt\s*:\s*(.+)$", blk, re.M | re.I)
        shot = dict(narration=n.group(1).strip() if n else "", prompt=p.group(1).strip() if p else "")
        explicit = re.search(r"^[ \t]*Shot cast:[ \t]*(.*)$", blk, re.M | re.I)
        if explicit:
            # Empty is an explicitly empty cast, not the legacy auto-detection path.
            shot["cast"] = [name.strip() for name in explicit.group(1).split(",") if name.strip()]
        shots.append(shot)
    return dict(title=g("TITLE"), hook=g("HOOK"), style=g("STYLE"), chars=chars, cont=cont, shots=shots, ending=g("ENDING"), caption=g("CAPTION"))
def kind_of(desc):
    return "animal" if re.search(r"\b(puppy|dog|cat|kitten|bird|cow|calf|rabbit|parrot|animal|squirrel|goat|monkey)\b", desc, re.I) else "human"
def count_in(prompt, nouns):
    """How many of a noun does the prompt ask for? Looks for a count word right before the noun; None when it does not say."""
    best = None
    for noun in nouns:
        for m in re.finditer(rf"((?:exactly |a |an |the )?(?:single|lone|one|two|three|pair of|a pair of|exactly one)\s+(?:\w+\s+){{0,2}}){re.escape(noun)}\b", prompt, re.I):
            w = re.sub(r"^(exactly|a|an|the)\s+", "", m.group(1).strip().lower()).split()[0]
            c = {"single": 1, "lone": 1, "one": 1, "two": 2, "three": 3, "pair": 2}.get(w)
            if c is not None: best = c if best is None else best
    return best
def emotion_state(prompt, kind):
    low = prompt.lower(); order = ["asleep", "guilty_or_shy", "awake_worried", "awake_happy", "awake_curious"]
    for st in order:
        if any(w in low for w in MOVES["emotion_words"].get(st, [])): return st
    return "awake_calm"
def purpose_of(i, n, narr, prompt):
    low = (narr + " " + prompt).lower()
    if i == 0: return "hook"
    if i >= n - 2: return "resolution"
    if any(w in low for w in ["निशान", "paw print", "footprint", "thread", "धागा", "clue"]): return "clue"
    if any(w in low for w in ["अरे", "तो ", "discover", "surprised", "found", "मिला", "ले गया"]): return "discovery"
    if i == n - 3: return "climax"
    return "setup" if i < n // 3 else "emotion"
def build(story_txt):
    S = parse_story(story_txt); n = len(S["shots"]); shots = []; prev_size = None; prev_tr = None; blooms = 0
    cont_chars = {nm: dict(kind=kind_of(d), identity=d) for nm, d in S["chars"].items()}
    timeline = []
    for k, v in S["cont"].items():            # "Rohan.footwear: from shot 3 barefoot"
        m = re.match(r"(\w+)\.(\w+)\s*$", k)
        if m:
            fs = re.search(r"from shot (\d+)\s*[,:]?\s*(.*)", v, re.I)
            if fs: timeline.append(dict(from_shot=int(fs.group(1)), subject=m.group(1), field=m.group(2), value=fs.group(2).strip()))
            else:
                cont_chars.setdefault(m.group(1), dict(kind="human", identity=""))[m.group(2)] = v
    for i, sh in enumerate(S["shots"]):
        prm, nar = sh["prompt"], sh["narration"]; low = prm.lower()
        size = next((s for key, s in SIZES if key in low), "medium")
        if size == prev_size and size in ("wide", "medium"): size = "close-up" if size == "medium" else "medium"   # never the same size twice in a row
        prev_size = size
        ang = re.search(r"(eye level|low angle|high angle|over-the-shoulder|bird)", low); angle = ang.group(1) if ang else "eye level"
        if "cast" in sh:
            present = sh["cast"]
            if len(set(present)) != len(present) or any(nm not in S["chars"] for nm in present):
                raise ValueError("explicit shot cast is not in the continuity registry")
        else:
            present = [nm for nm, d in S["chars"].items() if d.lower()[:28] in low or re.search(rf"\b{re.escape(nm.lower())}\b", low)]
        chars = []
        for nm in present:
            kind = cont_chars[nm]["kind"]; st = emotion_state(prm, kind)
            foot = cont_chars[nm].get("footwear", "")
            for ev in timeline:
                if ev["subject"] == nm and ev["field"] == "footwear" and ev["from_shot"] <= i + 1: foot = ev["value"]
            chars.append(dict(name=nm, kind=kind, emotion=st, footwear=foot or "as in reference", clothing=cont_chars[nm].get("clothing", "as in reference"), pose=""))
        objs = []
        for noun, forms in LEX["object_nouns"].items():
            c = count_in(prm, forms)
            if c is not None: objs.append(dict(name=noun, count=c, state="as in prompt"))
        anim = []
        for c in chars:
            for pr in MOVES["by_state"].get(c["emotion"] if c["kind"] == "animal" else ("sitting_human" if "sitting" in low and c["emotion"] == "awake_calm" else c["emotion"]), MOVES["by_state"]["awake_calm"]):
                if pr == "tail_wag" and c["kind"] != "animal": continue
                if c["kind"] == "human" and pr in ("tail_wag", "ear_flick", "hop"): continue
                anim.append(dict(target=c["name"], preset=pr, reason=f'{c["kind"]} is {c["emotion"].replace("_", " ")}'))
        if not chars: anim.append(dict(target="scene", preset="camera_drift", reason="no character in the picture: camera only"))
        purpose = purpose_of(i, n, nar, prm)
        tr = choose_transition(i, n, prm, S["shots"], prev_tr, blooms); prev_tr = tr; blooms += tr == "bloom"
        movement = "slow_push_in" if purpose in ("clue", "discovery", "emotion") else ("slow_pull_out" if purpose == "resolution" else "gentle_drift")
        neg = ["no text, letters, logos or watermarks", "no extra characters", "no distorted faces or hands", "no duplicated objects"]
        accept = [dict(id=f"S{i+1}-picture-shows-narration", check=f'The picture shows what the narration says: "{nar}"', critical=True, kind="vision")]
        for c in LEX["concepts"]:
            if any(w in nar for w in c["in_narration"]) and c["id"] != "puppy" or (c["id"] == "puppy" and any(w in nar for w in c["in_narration"])):
                accept.append(dict(id=f'S{i+1}-{c["id"]}', check=f'Picture must show: {c["visual"]}', critical=c["id"] in ("footprints", "missing_item"), kind="vision"))
        for o in objs: accept.append(dict(id=f'S{i+1}-count-{o["name"]}', check=f'Exactly {o["count"]} {o["name"]}(s) visible, as the prompt says', critical=True, kind="vision"))
        for c in chars:
            if c["kind"] == "human": accept.append(dict(id=f'S{i+1}-foot-{c["name"]}', check=f'{c["name"]} footwear: {c["footwear"]}', critical=True, kind="vision"))
        shots.append(dict(scene_id=f"S{(i // 3) + 1}", shot_id=i + 1, narration=nar, purpose=purpose, characters=chars, objects=objs,
            camera=dict(size=size, angle=angle, movement=movement), layers=dict(foreground=[o["name"] for o in objs], midground=[c["name"] for c in chars], background=["environment"]),
            lighting=next((w for w in LIGHT_WORDS if w in low), "soft natural light"), environment=prm.split(".")[0][:120],
            gemini_prompt=prm, negative=neg, animation=anim, sfx=[], transition=tr,
            timing=dict(words=words(nar), est_seconds=round(max(3.0, 0.6 + words(nar) / 2.8 + 1.15), 1)), acceptance=accept))
    return dict(title=S["title"], language="hi", style=S["style"], shots=shots,
                continuity=dict(characters=cont_chars, objects={}, timeline=timeline), closing_card=dict(component="magical-night-outro", page_name="Dadi Ki Kahani", narration="लाइक और फ़ॉलो कर लीजिए, कल मिलते हैं, दादी की कहानी में।", profile_photo=True, subtitles=False, on_screen_text=["Dadi Ki Kahani"]))
def choose_transition(i, n, prompt, shots, prev, blooms):
    """Pick by what the story does at this cut (see presets/transitions.json). Looks at the NEXT shot."""
    if i >= n - 1: return "dolly"
    a = prompt.lower(); b = shots[i + 1]["prompt"].lower()
    def place(p): return re.search(r"(lane|veranda|box|bushes|home|doorstep|room|garden|school|forest|river|market)", p).group(1) if re.search(r"(lane|veranda|box|bushes|home|doorstep|room|garden|school|forest|river|market)", p) else ""
    def tod(p): return "night" if re.search(r"moon|midnight|night", p) else ("evening" if re.search(r"evening|sunset|golden", p) else "day")
    cand = "dolly"
    if place(a) != place(b) and place(a) and place(b): cand = "cube"
    if tod(a) != tod(b): cand = "cube"
    if re.search(r"creeping|chase|runs|running|sudden|jump", b): cand = "whip"
    if re.search(r"sunrise|reunion|hug|friend", b) and i >= n // 2 and not "close-up" in b: cand = "bloom"
    if cand == "bloom" and (blooms >= 2 or prev == "bloom"): cand = "dolly"
    if cand == prev: cand = {"cube": "dolly", "dolly": "cube", "whip": "dolly", "bloom": "dolly"}[cand]
    return cand
if __name__ == "__main__":
    src, out = sys.argv[1:3]; plan = build(open(src, encoding="utf-8").read())
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); json.dump(plan, open(out, "w"), indent=1, ensure_ascii=False)
    print(f"plan: {len(plan['shots'])} shots, transitions: {[s['transition'] for s in plan['shots']]}")

