"""Original complete morning dialogue, replace only Meera's voice in a private copy.
Baseline narrator and mother stay byte-identical; no posting or checkpoint writes.
"""
import argparse
import json
import os
from pathlib import Path
import re
from narration_service.morning_dialogue import prepare,decode_private_json
from narration_service.character_story_audition import CAST,ALTERNATE_B,validate_turns
from narration_service.backend import check_audio
from narration_service.kitten_audio_quality import check_pcm
from mystery.narration_timing import trim_edges
from narration_service.speech_primitives import concatenate

CANDIDATE="Kokoro 82M / hf_beta (child suitability unverified)"

def prepare_source(raw,folder):
    data=decode_private_json(raw)
    cast=data.get("cast",{})
    if (cast.get("a",{}).get("name","").casefold()!="meera" or
        not re.search(r"\b(child|girl|schoolgirl|kid|[5-9][ -]year|1[0-2][ -]year)\b",cast["a"].get("description","").casefold()) or
        cast.get("b",{}).get("name","").casefold()!="maa"):
        raise ValueError("MIX_CAST_UNCONFIRMED")
    prepare(raw,folder)
    turns=json.loads((folder/"story.json").read_text(encoding="utf8"))
    (folder/"a-only.json").write_text(json.dumps({str(i):t["text"] for i,t in enumerate(turns) if t["who"]=="a"},ensure_ascii=False),encoding="utf8")

def mix(folder,candidate,out):
    turns=json.loads((folder/"story.json").read_text(encoding="utf8"))
    validate_turns(turns)
    timing=json.loads((folder/"timing.json").read_text(encoding="utf8"))
    if timing["voices"]!=dict(CAST,b=ALTERNATE_B) or len(timing["turns"])!=len(turns):
        raise ValueError("MIX_BASELINE_VOICE_COVERAGE")
    wanted={f"{i+1:02d}.wav" for i,t in enumerate(turns) if t["who"]=="a"}
    if {p.name for p in candidate.glob("*.wav")}!=wanted:
        raise ValueError("MIX_CANDIDATE_COVERAGE")
    paths=[]
    for i,(t,span) in enumerate(zip(turns,timing["turns"]),1):
        if span["who"]!=t["who"] or span["mood"]!=t["mood"]: raise ValueError("MIX_BASELINE_TIMELINE")
        if t["who"]=="a":
            path=candidate/f"{i:02d}.wav"
            trim_edges(path)
        else:
            path=folder/f"turn_{i:02d}.wav"
            if abs(check_audio(path)-(span["end"]-span["start"]))>.005:
                raise ValueError("MIX_BASELINE_LENGTH")
        check_audio(path);check_pcm(path);paths.append(path)
    temporary=out.with_suffix(".partial.wav")
    spans=concatenate(paths,temporary)
    if len(spans)!=len(turns) or not 20<=spans[-1]["end"]<=90:
        raise ValueError("MIX_DURATION")
    check_pcm(temporary)
    temporary.replace(out)
    out.with_suffix(".json").write_text(json.dumps({"voices":{"narrator":CAST["narrator"],"a":CANDIDATE,"b":ALTERNATE_B},
        "turns":[dict(span,who=t["who"]) for span,t in zip(spans,turns)],
        "status":"OWNER_LISTENING_REQUIRED"},indent=2),encoding="utf8")

def main():
    p=argparse.ArgumentParser();p.add_argument("stage",choices=("source","mix"));p.add_argument("folder",type=Path)
    p.add_argument("--candidate",type=Path);p.add_argument("--out",type=Path)
    a=p.parse_args();os.umask(0o077)
    try:
        if a.stage=="source": prepare_source(os.environ.pop("STUDIO_MORNING_DIALOGUE",""),a.folder)
        else: mix(a.folder,a.candidate,a.out)
    except Exception as exc:
        code=str(exc) if re.fullmatch(r"MIX_[A-Z_]+",str(exc)) else type(exc).__name__
        (a.folder/"mix-status.txt").write_text(code,encoding="ascii")
        print("Private mixed engine audition held:",code)
        return 1
    print("Private mixed engine audition "+a.stage+" complete; listener approval pending.")
    return 0
if __name__=="__main__": raise SystemExit(main())
