"""Full approved episode, owner-approved Dadi B performance, private audio only."""
import argparse
import json
import os
from pathlib import Path
import time
from contextlib import redirect_stdout, redirect_stderr

from .dadi_voice_preview import (PROFILES, ReferenceError, decode_reference,
                                 save_manifest, reference_preflight)
from .narrator_direction_preview import ProfileBackend
from .connected_voice_preview import concatenate, verify as verify_connected, words
from .independent_narration import stretch, validate_wav
from .narration_timing import trim_edges
from .narration_cleanup import clean

# Shorter inference groups reduce risk of model truncation without changing prose.
MAX_CHARS=160
MAX_GROUPS=16


def performance_profile(text,index,total,performance="B"):
    """Small, reversible performance choices; no text edits or inferred emotion labels."""
    base=dict(PROFILES["B"])
    if performance=="B":
        return base
    if performance!="B-plus":
        raise ReferenceError("INVALID_DADI_PERFORMANCE")
    # Punctuation is a delivery cue, not proof of the character's feelings.
    if "?" in text:
        return dict(base,label="Curious Dadi",exaggeration=.65,cfg=.33,tempo=.84)
    if "!" in text:
        return dict(base,label="Expressive Dadi",exaggeration=.67,cfg=.33,tempo=.86)
    if index==total-1:
        return dict(base,label="Reflective Dadi",exaggeration=.64,cfg=.34,tempo=.84)
    return dict(base,label="Gentle Dadi",exaggeration=.62,cfg=.35,tempo=.86)



def spoken_groups(lines):
    if not lines or any(not isinstance(x,str) or not x.strip() for x in lines):
        raise ReferenceError("APPROVED_TEXT_EMPTY")
    full=" ".join(" ".join(lines).split())
    remaining=full.split()
    parts=[]
    while remaining:
        count=0
        length=-1
        for w in remaining:
            if length+len(w)+1>MAX_CHARS:
                break
            count+=1
            length+=len(w)+1
        if not count:
            raise ReferenceError("APPROVED_TEXT_OVERSIZED_WORD")
        if count<len(remaining):
            choices=[i for i in range(max(1,count//2),count+1)
                     if remaining[i-1].rstrip('”"’\'').endswith(("।","!","?","…","."))]
            if not choices:
                choices=[i for i in range(max(1,count//2),count+1)
                     if remaining[i-1].rstrip('”"’\'').endswith((",",";",":"))]
            if choices:
                count=choices[-1]
        parts.append(" ".join(remaining[:count]))
        remaining=remaining[count:]
        if len(parts)>MAX_GROUPS:
            raise ReferenceError("APPROVED_EPISODE_EXCEEDS_PILOT_CAP")
    if " ".join(parts)!=full:
        raise ReferenceError("APPROVED_TEXT_COVERAGE")
    return parts


def summarize_asr(report):
    """Advisory flags, never a publication gate override or proof of accuracy."""
    flags=[]
    for i,check in enumerate(report["checks"],1):
        expected=len(words(check["expected"]))
        heard=len(words(check["recognized"]))
        diffs=check["possible_differences"]
        if not heard or len(diffs)/max(1,expected)>.30 or heard<.75*expected:
            flags.append(i)
    report["possible_coverage_issue_beats"]=flags
    report["status"]="ASR_REVIEW_REQUIRED" if flags else "OWNER_LISTENING_REQUIRED"
    report["limitation"]+=" Higher discrepancies require listening against the approved text. No automatic publish or retry."
    return report


def clean_beat(source, target):
    """Check and process the actual audio that will be concatenated and transcribed."""
    from narration_service.backend import check_audio
    meta = clean(source,target)
    check_audio(target)
    validate_wav(target.read_bytes())
    return meta


def generate(root,performance="B"):
    from .studio_store import connect
    from .studio_preview import select_ready, ready_script
    from .narration_cache import private_cache
    from narration_service.backend import ChatterboxCPU, Narrator, check_audio
    if not os.getenv("STUDIO_D1_ID") or not os.getenv("STUDIO_D1_TOKEN"):
        raise ReferenceError("PRIVATE_STORE_CONFIG")
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    ref=decode_reference(os.environ.pop("DADI_VOICE_REFERENCE",""),root)
    p=performance_profile("",0,2,performance)
    try:
        store=connect()
        selected=select_ready(store,"lesson",exact_genre=True)
        if not selected:
            raise ReferenceError("APPROVED_LESSON_UNAVAILABLE")
        story_id,slot=selected
        script=ready_script(store,story_id,1,slot)
        lines=[s["narration"] for s in script["shots"]]
        groups=spoken_groups(lines)
        os.environ["STUDIO_NARRATION_SCOPE"]=story_id+":1"
        cache=private_cache()
        started=time.monotonic()
        paths=[]
        cleanup_reports=[]
        directions=[]
        with cache.locked():
            with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
                shared=ChatterboxCPU()
                shared.model.prepare_conditionals(str(ref),exaggeration=p["exaggeration"])

            ref.unlink(missing_ok=True)
            print("Private approved Dadi reference conditioning completed.")
            for i,text in enumerate(groups):
                if time.monotonic()-started>35*60:
                    raise ReferenceError("FULL_NARRATION_TIME_CAP")
                cache.reserve_local()
                direction=performance_profile(text,i,len(groups),performance)
                directions.append(direction)
                narrator=Narrator(ProfileBackend(shared,direction))
                raw=root/"current.raw.wav"
                temp=root/"current.partial.wav"
                output=root/f"beat-{i:02}.wav"
                try:
                    with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
                        narrator.synthesize(text,"warm",raw)
                    stretch(raw,temp,direction["tempo"])
                    trim_edges(temp)
                    check_audio(temp)
                    validate_wav(temp.read_bytes())
                    cleanup_reports.append(clean_beat(temp,output))
                    paths.append(output)
                finally:
                    raw.unlink(missing_ok=True)
                    temp.unlink(missing_ok=True)
            spans=concatenate(paths,root/"full.partial.wav")
            manifest={"story_id":story_id,"part":1,"original_shots":len(lines),
                      "connected_beats":len(groups),"duration_seconds":spans[-1]["end"],
                      "profile":performance,"voice":"owner-selected authorized Dadi reference","direction":directions,
                      "intended_word_count":len(words(" ".join(groups))),
                      "intended_words_per_minute":round(len(words(" ".join(groups)))*60/spans[-1]["end"]),
                      "cleanup":cleanup_reports,
                      "beats":[dict(span,text=group,clip=path.name)
                               for span,group,path in zip(spans,groups,paths)]}
            save_manifest(root,manifest)
            (root/"full.partial.wav").replace(root/"full.wav")
        print("Private complete approved episode audio generated.")
    finally:
        ref.unlink(missing_ok=True)


def verify(root,model_path):
    verify_connected(root,model_path)
    p=root/"report.json"
    report=summarize_asr(json.loads(p.read_text(encoding="utf-8")))
    tmp=root/"report.partial.json"
    tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(p)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["check","generate","verify"])
    p.add_argument("root",type=Path)
    p.add_argument("--model",type=Path)
    p.add_argument("--performance",choices=["B","B-plus"],default="B")
    a=p.parse_args()
    try:
        if a.mode=="check":
            reference_preflight(a.root)
        elif a.mode=="generate":
            generate(a.root,a.performance)
        else:
            verify(a.root,a.model)
    except Exception as exc:
        code=str(exc) if isinstance(exc,ReferenceError) else (
            "FULL_NARRATION_ERROR" if a.mode=="generate" else
            "REFERENCE_CHECK_ERROR" if a.mode=="check" else "ASR_ERROR")
        if a.mode!="verify":
            a.root.mkdir(mode=0o700,parents=True,exist_ok=True)
            (a.root/"status.txt").write_text(code,encoding="ascii")
        print("Private Dadi full narration held: "+code)
        raise SystemExit(1) from None


if __name__=="__main__":
    main()
