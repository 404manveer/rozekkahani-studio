"""Ananya connected-phrase performance audition, independent of ASR."""
import argparse
import math
import json
import os
from pathlib import Path
import struct
import traceback
import wave
from dataclasses import dataclass

from .contracts import Sample
from .ananya_preview import GENRES, MAX_GROUPS
from mystery.connected_voice_preview import concatenate, words
from narration_service.backend import check_audio

@dataclass(frozen=True)
class Direction:
    label: str
    speed: float
    gain_db: float
    reason: str

NEUTRAL=Direction("natural",.90,0.0,"ordinary narration")
GENTLE=Direction("gentle",.86,-1.0,"gentle or polite phrasing")
EMPHASIS=Direction("emphasis",.94,1.5,"contrast, urgency or reveal wording")
QUESTION=Direction("curious",.88,.6,"question or opening hook")
WARM=Direction("warm",.87,-.5,"closing payoff")

GENTLE_PHRASES=("धीरे से","प्यार से","कृपया","बेटा","बेटी","मुस्कुराकर","माफ करना","धन्यवाद","हौसला")
EMPHASIS_PHRASES=("अचानक","तभी","लेकिन","मगर","फिर भी","आखिर","आखिरकार","एकदम","तुरंत","सच","हैरान","वरना","रुको")

def sentence_end(text):
    return text.rstrip().rstrip('”"’\'»').rstrip().endswith(("।","?","!","." ,"…"))

def has_phrase(tokens, phrases):
    padded=" "+" ".join(tokens)+" "
    return any(" "+" ".join(words(phrase))+" " in padded for phrase in phrases)

def plan(groups):
    """Use approved connected groups, explicit signals first, story position second.

    Do not insert a rate change mid-thought. Conflicting cues stay neutral.
    This is a heuristic delivery plan, not inferred word timestamps or acting.
    """
    if not groups:
        raise ValueError("NO_CONNECTED_GROUPS")
    result=[]
    for i,text in enumerate(groups):
        if i and not sentence_end(groups[i-1]):
            previous=result[-1]
            result.append(Direction(previous.label,previous.speed,previous.gain_db,"continuation of same connected thought"))
            continue
        tokens=words(text)
        gentle=has_phrase(tokens,GENTLE_PHRASES)
        emphatic=has_phrase(tokens,EMPHASIS_PHRASES)
        if gentle and emphatic:
            direction=NEUTRAL
        elif gentle:
            direction=GENTLE
        elif emphatic:
            direction=EMPHASIS
        elif "?" in text or i==0 and len(groups)>1:
            direction=QUESTION
        elif i==len(groups)-1 and len(groups)>1:
            direction=WARM
        else:
            direction=NEUTRAL
        result.append(direction)
    return result

def gentle_gain(path, db):
    """Bounded fade-in/out gain on whole connected thought, never normalize globally."""
    if not math.isfinite(db) or abs(db)>1.5:
        raise ValueError("UNSAFE_GAIN")
    with wave.open(str(path),"rb") as w:
        params=w.getparams()
        raw=w.readframes(w.getnframes())
    if params.nchannels!=1 or params.sampwidth!=2 or not raw:
        raise ValueError("PCM_REQUIRED")
    values=[v[0] for v in struct.iter_unpack("<h",raw)]
    peak=max(abs(v) for v in values)
    requested=10**(db/20)
    # A loud existing beat needs no boost. No clipping or limiting.
    gain=min(requested,max(1,32700/max(peak,1))) if requested>1 else requested
    if abs(gain-1)<.005:
        return 0.0
    fade=max(1,min(round(.08*params.framerate),len(values)//3))
    for i,value in enumerate(values):
        weight=min(1,i/fade,(len(values)-1-i)/fade)
        weight=.5-.5*math.cos(math.pi*max(0,weight))
        values[i]=round(value*(1+(gain-1)*weight))
    with wave.open(str(path),"wb") as w:
        w.setparams(params)
        w.writeframes(struct.pack("<"+"h"*len(values),*values))
    return round(20*math.log10(gain),2)

def generate(backend, manifest, root, revision, join=concatenate):
    data=json.loads(manifest.read_text(encoding="utf8"))
    groups=data["groups"]
    if data["genre"] not in GENRES or not 1<=len(groups)<=MAX_GROUPS or " ".join(groups)!=data["text"]:
        raise ValueError("WORD_COVERAGE")
    samples=[Sample(data["genre"],group) for group in groups]
    directions=plan(groups)
    root.mkdir(mode=0o700,parents=True,exist_ok=False)
    paths,details=[],[]
    for i,(sample,direction) in enumerate(zip(samples,directions)):
        path=root/f"directed-{i:02}.wav"
        backend.synthesize_at(sample,path,direction.speed)
        duration=check_audio(path)
        actual=gentle_gain(path,direction.gain_db)
        if abs(check_audio(path)-duration)>.001:
            raise ValueError("TIMING_CHANGED_AFTER_GAIN")
        paths.append(path)
        details.append({"text":sample.text,"profile":direction.label,"speed":direction.speed,
                        "requested_gain_db":direction.gain_db,"applied_gain_db":actual,
                        "reason":direction.reason})
    spans=join(paths,root/"directed.partial.wav")
    changed=sum(x["speed"]!=.90 or x["applied_gain_db"]!=0 for x in details)
    report={"voice":"Ananya","revision":revision,"genre":data["genre"],
            "duration_seconds":spans[-1]["end"],"changed_beats":changed,"beats":[dict(x,**span) for x,span in zip(details,spans)],
            "limitation":"Phrase-level speed and gentle dynamics, not word-level alignment or true emotion control. No pitch shift, no text rewrite. Listening required."}
    (root/"directed-report.json").write_text(json.dumps(report,ensure_ascii=False),encoding="utf8")
    (root/"directed.partial.wav").replace(root/"directed.wav")
    print(f"Private directed Ananya: {changed} of {len(details)} connected beats adjusted.")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("root",type=Path)
    p.add_argument("model",type=Path)
    args=p.parse_args()
    try:
        os.umask(0o077)
        from contextlib import redirect_stdout,redirect_stderr
        from .providers import KittenAnanya
        for key in ("STUDIO_D1_TOKEN","CF_API_TOKEN","HF_TOKEN","BOT_TOKEN","DADI_VOICE_REFERENCE"):
            os.environ.pop(key,None)
        with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
            generate(KittenAnanya(args.model,"cpu"),args.source,args.root,(args.model/"revision.txt").read_text().strip())
        print("Directed Ananya audio ready for private delivery.")
    except Exception as exc:
        frames=traceback.extract_tb(exc.__traceback__)
        print("Directed Ananya held:",type(exc).__name__,"at"," > ".join(f"{Path(f.filename).name}:{f.lineno}:{f.name}" for f in frames[-3:]))
        raise SystemExit(1) from None
