"""SCENE rules: can the engine draw this story, is it scary without being unsafe, is it the right length?"""
import json, re, sys
from collections import Counter
SETS="front court lane pit room corridor forest".split(); TYPES="man woman old_man old_woman boy girl ghost_child white_lady".split()
DO="stand walk run sneak back_away crouch point raise_lamp pull_rope wave cover_face reach talk fall hug glide reveal lunge".split(); MOVE="walk run sneak back_away glide lunge".split(); MOOD="calm happy worried scared shocked angry sad thinking".split()
FX="window_lit door_open shadow eyes lamp_dying dark thunder rain fog memory day shake".split(); PROPS="lantern slipper key lock ring letter book photo diya bell doll clock footprints stick rope".split(); VIEW="wide medium close".split(); CMOVE="push pull pan snap still".split()
PURPOSES="hook stakes contrast urgency build first_reveal reaction clue decision obstacle proof evidence turn race memory emotion final_reveal lesson twist cliffhanger end".split()
UNSAFE=["ख़ून","खून","लहू","आत्महत्या","फाँसी","फांसी","गला काट","गला घोंट","चाकू","बलात्कार","लाश के टुकड़े","शराब","सिगरेट","blood","gore","suicide","kill"]
words=lambda t:len(re.findall(r"[\u0900-\u097F\w]+",t))
def check(st):
    F=[]; f=lambda r,m:F.append((r,m)); cast=st.get("cast") or {}; sh=st.get("shots") or []
    if not 1<=len(cast)<=6: f("SCENE-001","the cast must have 1 to 6 people")
    for n,c in cast.items():
        if c.get("type") not in TYPES: f("SCENE-001",f"'{n}' has unknown type '{c.get('type')}'")
        if n=="narrator": f("SCENE-001","'narrator' cannot be a cast name")
    if not 15<=len(sh)<=20: f("SCENE-002",f"{len(sh)} shots; use 15 to 20")
    tot=sum(words(v.get("text","")) for s in sh for v in s.get("voices",[]))
    if not 105<=tot<=175: f("SCENE-003",f"{tot} spoken words in total; use 115 to 165 so the reel stays 50 to 75 seconds")
    acts=scares=0; prev=[]
    for i,s in enumerate(sh,1):
        sc=s.get("scene") or {}; cam=s.get("camera") or {}; vs=s.get("voices") or []
        if sc.get("set") not in SETS: f("SCENE-004",f"shot {i}: unknown place '{sc.get('set')}'")
        if not 1<=len(vs)<=2: f("SCENE-003",f"shot {i}: needs 1 or 2 spoken lines")
        for v in vs:
            if v.get("who")!="narrator" and v.get("who") not in cast: f("SCENE-001",f"shot {i}: speaker '{v.get('who')}' is not in the cast")
            if cast.get(v.get("who"),{}).get("type")=="white_lady": f("SCENE-005",f"shot {i}: the white lady never speaks")
            if re.search(r"[A-Za-z]{2,}",v.get("text","")): f("SCENE-003",f"shot {i}: write the spoken line in Devanagari only")
        if sum(words(v.get("text","")) for v in vs)>17: f("SCENE-003",f"shot {i}: the line is too long (17 words at most)")
        if s.get("narration","").split()!=" ".join(v.get("text","") for v in vs).split(): f("SCENE-003",f"shot {i}: 'narration' must be exactly the spoken lines joined")
        A=sc.get("actors") or []; ins=sc.get("insert")
        if ins:
            if ins.get("prop") not in PROPS: f("SCENE-006",f"shot {i}: unknown object '{ins.get('prop')}'")
            if ins.get("prop")=="photo" and (ins.get("of") not in cast or cast[ins["of"]]["type"]=="white_lady"): f("SCENE-006",f"shot {i}: a photo needs 'of': a cast name")
        elif not A: f("SCENE-004",f"shot {i}: nobody is in the shot and there is no object close-up")
        if len(A)>3: f("SCENE-004",f"shot {i}: at most 3 people in a shot")
        if len({a.get("name") for a in A})!=len(A): f("SCENE-004",f"shot {i}: the same person appears twice")
        for a in A:
            n=a.get("name"); w=cast.get(n,{}).get("type")=="white_lady"
            if n not in cast: f("SCENE-001",f"shot {i}: '{n}' is not in the cast")
            if a.get("do","stand") not in DO: f("SCENE-005",f"shot {i}: unknown action '{a.get('do')}'")
            if a.get("mood","calm") not in MOOD: f("SCENE-005",f"shot {i}: unknown mood '{a.get('mood')}'")
            if a.get("hold") and a["hold"] not in PROPS: f("SCENE-006",f"shot {i}: unknown object '{a['hold']}'")
            if a.get("do") in MOVE and a.get("to") is None and a["do"]!="lunge": f("SCENE-005",f"shot {i}: '{n}' must move somewhere: add 'to' (0 to 1)")
            if a.get("do") in("reveal","lunge","glide") and not w: f("SCENE-005",f"shot {i}: only the white_lady can '{a['do']}'")
            if w and a.get("do","stand") not in("stand","point","glide","reveal","lunge"): f("SCENE-005",f"shot {i}: the white_lady can only stand, point, glide, reveal or lunge")
            for q in("x","to"):
                if a.get(q) is not None and not(isinstance(a[q],(int,float)) and 0<=a[q]<=1): f("SCENE-005",f"shot {i}: '{q}' must be a number from 0 to 1")
            acts+=a.get("do","stand")!="stand"
        P=sorted(a["x"] for a in A if isinstance(a.get("x"),(int,float)))
        if any(b-a<.055 for a,b in zip(P,P[1:])): f("SCENE-004",f"shot {i}: two people stand on the same spot; keep x at least 0.08 apart")
        for x in sc.get("fx") or []:
            if x not in FX: f("SCENE-007",f"shot {i}: unknown effect '{x}'")
        if cam.get("view") not in VIEW or cam.get("move","push") not in CMOVE: f("SCENE-008",f"shot {i}: camera needs view {VIEW} and move {CMOVE}")
        prev.append((cam.get("view"),bool(ins)))
        if len(prev)>=4 and len(set(prev[-4:]))==1: f("SCENE-008",f"shots {i-3} to {i} all use the same camera view; vary them")
        g=any(cast.get(a.get("name"),{}).get("type") in("white_lady","ghost_child") for a in A); scares+=bool(sc.get("scare")) or "eyes" in(sc.get("fx") or []) or "shadow" in(sc.get("fx") or []) or g or("window_lit" in(sc.get("fx") or []))
    if len({s.get("scene",{}).get("set") for s in sh})<2: f("SCENE-004","use at least 2 different places")
    if acts<len(sh)*.4: f("SCENE-005","too little movement: at least 40% as many actions as shots")
    se=st.get("series") or {}
    need=st.get("scares_needed",3)                          # Story Studio: only its horror stories need scares; every other script keeps the old rule
    if scares<need: f("SCARE-001",f"at least {need} shots must show something scary (ghost, eyes, shadow, lit window)")
    n=sum(bool(s.get("scene",{}).get("scare")) for s in sh)
    if n>2: f("SCARE-001","at most 2 jump scares, or they stop working")
    if need and se.get("part",0)<se.get("of",0) and sh and not sh[-1].get("scene",{}).get("scare"): f("SCARE-001","the cliffhanger shot needs \"scare\": true")
    txt=" ".join(s.get("narration","") for s in sh)+" "+st.get("title","")+" "+st.get("caption","")
    for w in UNSAFE:
        if w.lower() in txt.lower(): f("SAFE-001",f"remove '{w}': scary is fine, blood, self-harm and gore are not")
    if not(st.get("title","").strip() and st.get("caption","").strip()): f("SCENE-009","title and caption are required")
    if re.search(r"like करें|share करें|शेयर कर|लाइक कर|tag",st.get("caption",""),re.I): f("SAFE-002","no like/share/tag bait in the caption (Facebook policy)")
    return F
