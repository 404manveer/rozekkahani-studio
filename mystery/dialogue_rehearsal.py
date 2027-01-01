"""Read-only approved dialogue excerpt or owner's private acting scene; free CPU speech and speech-only timing.

No new story, no D1 writes, no publishing, no music, no voice cloning.
The excerpt is a private acting/voice audition, not a full episode.
"""
import argparse
import copy
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import wave

from narration_service.audition.contracts import Sample
from narration_service.audition.directed import gentle_gain
from .dialogue_performance import delivery
from narration_service.backend import check_audio
from .ananya_narration import REVISION
from .narration_timing import trim_edges

RATE=24000
FEMALE={"woman","old_woman","girl","ghost_child"}
MALE={"man","old_man","boy"}
MAX_LINES=14
GENRES={"mystery","suspense","horror","psychological","interactive"}

def lines(shots):
    return [v for s in shots for v in s["voices"]]

def voice_cast(cast, utterances):
    speakers=list(dict.fromkeys(v["who"] for v in utterances))
    result={"narrator":"Ananya"} if "narrator" in speakers else {}
    female=[n for n in speakers if cast.get(n,{}).get("type") in FEMALE]
    male=[n for n in speakers if cast.get(n,{}).get("type") in MALE]
    if len(female)>1 or len(male)>2 or len(female)+len(male)+("narrator" in speakers)!=len(speakers):
        raise ValueError("CAST_UNAVAILABLE")
    if female: result[female[0]]="Priya"
    for name, voice in zip(male, ("hm_psi","hm_omega")):
        result[name]=voice
    return result

ACTING_MOODS = {
    "fear": "scared", "suspicion": "thinking", "anger": "angry",
    "affection": "calm", "shock": "shocked", "whisper": "scared",
    "sad": "sad", "calm": "calm",
}

def manual_scene(raw):
    """Owner-only transient input: speaker|emotion|Hindi line, one turn per row.
    First speaker is female, second male. Never changes a stored story or approval.
    Only the private rehearsal consumes this format.
    """
    if not raw or not raw.strip():
        raise ValueError("MANUAL_SCENE_MISSING")
    if len(raw)>2400:
        raise ValueError("MANUAL_SCENE_INVALID")
    rows=[]
    names=[]
    for row in raw.lstrip("\ufeff").splitlines():
        if not row.strip(): continue
        parts=row.split("|")
        if len(parts)!=3:
            raise ValueError("MANUAL_SCENE_INVALID")
        name,emotion,text=parts
        name=name.strip(); emotion=emotion.strip(); text=text.strip()
        if not re.fullmatch(r"[\u0900-\u097fA-Za-z]{1,24}",name) or emotion not in ACTING_MOODS:
            raise ValueError("MANUAL_SCENE_INVALID")
        if re.search(r"[A-Za-z]", text):
            raise ValueError("MANUAL_SCENE_INVALID")
        Sample("mystery",text)
        if name not in names: names.append(name)
        rows.append((name,emotion,text))
    if not (3<=len(rows)<=8 and len(names)==2 and 36<=sum(len(t.split()) for _,_,t in rows)<=74):
        raise ValueError("MANUAL_SCENE_INVALID")
    if any(a[0]==b[0] for a,b in zip(rows,rows[1:])):
        raise ValueError("MANUAL_SCENE_INVALID")
    ids=dict(zip(names,("a","b")))
    cast={"a":{"type":"woman","color":"purple"}, "b":{"type":"man","color":"teal"}}
    shots=[]
    for i,(name,emotion,text) in enumerate(rows):
        who=ids[name]
        actors=[{"name":n,"x":x,"face":face,"do":"talk" if n==who else "stand",
                 "mood":ACTING_MOODS[emotion] if n==who else ("worried" if emotion in ("fear","shock","whisper") else "calm")}
                 for n,x,face in (("a",.35,"right"),("b",.65,"left"))]
        if emotion=="whisper":
            next(a for a in actors if a["name"]==who)["look_back"]=True
        shots.append({"narration":text,"voices":[{"who":who,"text":text,"emotion":emotion}],
                      "scene":{"set":"corridor","actors":actors,"fx":[]},
                      "camera":{"view":"wide" if i==0 else "medium","on":["a","b"] if i==0 else [who],"move":"still"}})
    return {"genre":"mystery","series":{"id":"private-acting","part":1,"of":1},
            "cast":cast,"shots":shots,"dialogue_preview":True,"manual_rehearsal":True,
            "dialogue_cast":voice_cast(cast,lines(shots))}

def manual_source(path):
    data=manual_scene(os.getenv("STUDIO_DIALOGUE_SCENE",""))
    path.write_text(json.dumps(data,ensure_ascii=False),encoding="utf8")
    print("Owner-supplied private acting scene loaded; no AI review or database access.")

def choose_excerpt(script):
    if script.get("custom") or script.get("genre") not in GENRES:
        return None
    shots=script["shots"]
    candidates=[]
    for start in range(len(shots)):
        for end in range(start+3,min(len(shots),start+8)+1):
            seq=shots[start:end]; group=lines(seq)
            if any(s.get("scene",{}).get("scare") for s in seq): continue
            spoken=[v for v in group if v["who"]!="narrator"]
            speakers={v["who"] for v in spoken}
            turns=sum(a["who"]!=b["who"] for a,b in zip(spoken,spoken[1:]))
            count=sum(len(v["text"].split()) for v in group)
            if not (2<=len(speakers)<=3 and turns>=2 and len(group)<=MAX_LINES and 36<=count<=74
                    and len(spoken)>=.65*len(group)): continue
            # In the audition, speakers need to be visibly acting, not disembodied dialogue.
            if any(v["who"]!="narrator" and v["who"] not in {a["name"] for a in s["scene"].get("actors",[])}
                   for s in seq for v in s["voices"]): continue
            try:
                casting=voice_cast(script["cast"],group)
                for v in group:
                    Sample("suspense"," ".join(v["text"].split()))
            except ValueError:
                continue
            candidates.append(((turns, -abs(count-55), -start), seq, casting))
    if not candidates: return None
    _, seq, casting=max(candidates,key=lambda c:c[0])
    result=copy.deepcopy(script)
    result["shots"]=copy.deepcopy(seq)
    result["dialogue_preview"]=True
    result["dialogue_cast"]=casting
    # Private excerpt is not a new episode. Hide series overlay only.
    result["series"]=dict(script["series"],part=1,of=1)
    for s in result["shots"]:
        s["scene"]["fx"]=[fx for fx in s["scene"].get("fx",[]) if fx!="shake"]
    assert lines(result["shots"])==lines(seq)
    return result

def select(reader, validate):
    from .story_studio import Hold
    for row in sorted(reader.find("ready"),key=lambda r:r.get("created",0),reverse=True):
        if row.get("genre") not in GENRES: continue
        for part in range(1,len(row.get("parts",[]))+1):
            try: script=validate(reader,row["id"],part,"evening")
            except Hold: continue
            excerpt=choose_excerpt(script)
            if excerpt: return excerpt
    raise ValueError("NO_APPROVED_DIALOGUE_EXCERPT")

def source(path):
    from .studio_store import CloudflareD1
    from .studio_preview import ready_script
    from narration_service.audition.source import ApprovedStoryReader
    db=CloudflareD1(os.environ["CF_ACCOUNT_ID"],os.environ["STUDIO_D1_ID"],os.environ["STUDIO_D1_TOKEN"])
    data=select(ApprovedStoryReader(db),ready_script)
    path.write_text(json.dumps(data,ensure_ascii=False),encoding="utf8")
    print("Selected independently approved private dialogue excerpt; no story rewrite.")

def utterances(story):
    for i, shot in enumerate(story["shots"],1):
        for j,v in enumerate(shot["voices"]):
            yield f"v{i:02d}_{j}.wav",v

def kitten(story, folder, model_path):
    from kittenml import KittenTTS
    import soundfile as sf
    if (model_path/"revision.txt").read_text().strip()!=REVISION:
        raise ValueError("MODEL_REVISION")
    model=KittenTTS(str(model_path),backend="onnx",device="cpu",weights="int8")
    for (name,v),direction in zip(utterances(story),delivery(story["shots"])):
        voice=story["dialogue_cast"][v["who"]]
        if voice not in ("Ananya","Priya"): continue
        text=" ".join(v["text"].split())
        path=folder/name
        sf.write(str(path),model.generate(text,language="hi",voice=voice,speed=direction.speed),RATE,subtype="PCM_16")
        check_audio(path); gentle_gain(path,direction.gain_db); check_audio(path)

def male(story,folder):
    sys.path.insert(0,os.environ["ENGINE_DIR"])
    from .pronounce import say
    for (name,v),direction in zip(utterances(story),delivery(story["shots"])):
        voice=story["dialogue_cast"][v["who"]]
        if voice not in ("hm_psi","hm_omega"): continue
        path=folder/name
        say(v["text"],str(path),voice,direction.speed,strict=True)
        check_audio(path); gentle_gain(path,direction.gain_db); check_audio(path)

def timeline(story,folder):
    # Sample-accurate schedule; timeline and mix use one source of truth.
    mix=bytearray(); result=[]
    def pause(seconds): mix.extend(b"\0\0"*round(seconds*RATE))
    def now(): return len(mix)/2/RATE
    for i,shot in enumerate(story["shots"],1):
        start=now(); pause(.08); clips=[]
        for j,v in enumerate(shot["voices"]):
            name=f"v{i:02d}_{j}.wav"; path=folder/name
            check_audio(path); trim_edges(path); check_audio(path)
            with wave.open(str(path),"rb") as w:
                if w.getframerate()!=RATE or w.getnchannels()!=1 or w.getsampwidth()!=2:
                    raise ValueError("PCM_FORMAT")
                n=w.getnframes()
                clips.append(dict(f=name,who=v["who"],t=now(),d=n/RATE))
                mix.extend(w.readframes(n))
            pause(.12)
        pause(.10)
        if now()-start<1.9: pause(1.9-(now()-start))
        result.append(dict(n=i,t0=start,t1=now(),clips=clips))
    if not 15<=now()<=45: raise ValueError("MEASURED_EXCERPT_DURATION")
    with wave.open(str(folder/"mix.wav"),"wb") as w:
        w.setparams((1,2,RATE,0,"NONE","not compressed")); w.writeframes(mix)
    (folder/"timeline.json").write_text(json.dumps(result),encoding="utf8")
    print(f"Prepared {sum(len(s['clips']) for s in result)} dialogue turns; {now():.1f}s; speech only.")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["source","manual","kitten","male","timeline"])
    p.add_argument("story",type=Path); p.add_argument("--folder",type=Path)
    p.add_argument("--model",type=Path)
    a=p.parse_args()
    try:
        os.umask(0o077)
        if a.stage=="source": source(a.story); return
        if a.stage=="manual":
            a.story.parent.mkdir(parents=True,exist_ok=True)
            manual_source(a.story); return
        story=json.loads(a.story.read_text(encoding="utf8"))
        a.folder.mkdir(parents=True,exist_ok=True)
        # Underlying model diagnostics may contain original words.
        from contextlib import redirect_stdout,redirect_stderr
        if a.stage=="timeline": timeline(story,a.folder); return
        with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
            (kitten(story,a.folder,a.model) if a.stage=="kitten" else male(story,a.folder))
        print(a.stage+" private speech complete.")
    except Exception as exc:
        code=str(exc) if isinstance(exc,ValueError) and str(exc) in {
            "MANUAL_SCENE_MISSING","MANUAL_SCENE_INVALID","INVALID_SAMPLE","INVALID_HINDI_TEXT",
            "NO_APPROVED_DIALOGUE_EXCERPT","MEASURED_EXCERPT_DURATION","PCM_FORMAT","MODEL_REVISION"} else type(exc).__name__
        print("Private dialogue rehearsal held:",a.stage,code)
        if a.folder:
            a.folder.mkdir(parents=True,exist_ok=True)
            (a.folder/"status.txt").write_text(a.stage+":"+code)
        raise SystemExit(1) from None
if __name__=="__main__": main()
