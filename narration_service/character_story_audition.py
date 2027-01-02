"""Complete, owner-supplied dialogue story; private audio audition only.
A single approved narrator plus two distinct native Hindi character voices.
No D1 writes, story review, voice cloning, paid inference, images or publishing.
"""
import argparse
import gc
import json
import os
from pathlib import Path
import re
import sys
import traceback

from narration_service.audition.contracts import Sample
from narration_service.kitten_ternary_audition import download as download_narrator, load_model, synthesize_raw, write_segment
from narration_service.kitten_ternary_story import performance, SOFT_GAIN
from narration_service.kitten_audio_quality import check_raw, story_gain, check_pcm
from narration_service.backend import check_audio
from narration_service.speech_primitives import concatenate
from mystery.narration_timing import trim_edges

MINI_REPO="KittenML/kitten-tts-2-mini"
MINI_REVISION="8e89ae2a718ee4bb893c67d67657e520e6112faf"
MINI_FILES=("config.json","vocab.json","kitten_tts_2_mini.safetensors","voices_hi.npz")
CAST={"narrator":"Hindi","a":"Ananya","b":"Priya"}
ALTERNATE_B="Mithi v2 Flash / Vaidehi"
MOODS={"calm":"mundane","suspicion":"contemplative","fear":"nervous",
       "urgent":"excited","surprise":"surprised","anger":"angry",
       "affection":"tender","warm":"tender","sad":"sad"}
# Mini provides native pace, not true emotion tags; these are mild acting cues.
PACE={"calm":.90,"suspicion":.88,"fear":.92,"urgent":.95,"surprise":.94,
      "anger":.94,"affection":.86,"warm":.87,"sad":.86}

def unwrap_story(raw):
    """Accept only known copy/paste wrappers, never discard story rows."""
    rows=raw.lstrip("\ufeff").strip().splitlines()
    if len(rows)>=2 and rows[0].strip() in ("```","```powershell","```text") and rows[-1].strip()=="```":
        rows=rows[1:-1]
    if len(rows)>=2 and rows[0].strip()=="@'" and rows[-1].strip() in (
        "'@", "'@ | gh secret set STUDIO_DIALOGUE_STORY --repo 404manveer/rozekkahani-studio"):
        rows=rows[1:-1]
    return rows

def parse_story(raw):
    if not isinstance(raw,str) or not raw.strip():
        raise ValueError("MANUAL_STORY_MISSING")
    if len(raw)>5000:
        raise ValueError("MANUAL_STORY_INVALID")
    turns=[]
    for number,line in enumerate(unwrap_story(raw),1):
        if not line.strip(): continue
        parts=line.split("|")
        if len(parts)!=3: raise ValueError(f"MANUAL_ROW_FIELDS_{number}_{len(parts)}")
        who,mood,text=(p.strip() for p in parts)
        if who not in CAST or mood not in MOODS or any(c in text for c in "[]<>()") or re.search(r"[A-Za-z]",text):
            raise ValueError(f"MANUAL_ROW_LABEL_OR_TEXT_{number}")
        try:
            Sample("mystery",text) # bounded Hindi input, no accidental rewrite
        except ValueError as exc:
            raise ValueError(f"MANUAL_ROW_HINDI_{number}") from exc
        turns.append({"who":who,"mood":mood,"text":text})
    validate_turns(turns)
    return turns

def validate_turns(turns):
    if not isinstance(turns,list) or not 8<=len(turns)<=18:
        raise ValueError("MANUAL_STORY_INVALID")
    if any(not isinstance(t,dict) or set(t)!={"who","mood","text"} or t["who"] not in CAST or t["mood"] not in MOODS for t in turns):
        raise ValueError("MANUAL_STORY_INVALID")
    for t in turns:
        Sample("mystery",t["text"])
        if any(c in t["text"] for c in "[]<>()") or re.search(r"[A-Za-z]",t["text"]):
            raise ValueError("MANUAL_STORY_INVALID")
    if turns[0]["who"]!="narrator" or turns[-1]["who"]!="narrator":
        raise ValueError("MANUAL_STORY_INVALID")
    spoken=[t for t in turns if t["who"]!="narrator"]
    if any(sum(t["who"]==who for t in spoken)<2 for who in ("a","b")):
        raise ValueError("MANUAL_STORY_INVALID")
    if sum(a["who"]!=b["who"] for a,b in zip(spoken,spoken[1:]))<3:
        raise ValueError("MANUAL_STORY_INVALID")
    words=sum(len(t["text"].split()) for t in turns)
    dialog_words=sum(len(t["text"].split()) for t in spoken)
    if not 70<=words<=170 or dialog_words<words*.5 or len(spoken)<len(turns)*.5:
        raise ValueError("MANUAL_STORY_INVALID")
    return turns

def source(folder):
    turns=parse_story(os.environ.pop("STUDIO_DIALOGUE_STORY",""))
    (folder/"story.json").write_text(json.dumps(turns,ensure_ascii=False),encoding="utf8")
    print("Private owner story parsed; dialogue-majority and exact speaker labels validated.")

def download(folder):
    from huggingface_hub import HfApi,snapshot_download
    download_narrator(folder/"narrator")
    mini=folder/"mini"
    sha=HfApi().model_info(MINI_REPO,revision=MINI_REVISION,token=False).sha
    if sha!=MINI_REVISION: raise ValueError("MODEL_REVISION_UNAVAILABLE")
    snapshot_download(repo_id=MINI_REPO,revision=sha,local_dir=str(mini),
                      allow_patterns=list(MINI_FILES)+["g2p/**"],token=False)
    for file in MINI_FILES:
        if not (mini/file).is_file(): raise ValueError("MODEL_FILE_MISSING")
    (mini/"revision.txt").write_text(sha,encoding="ascii")
    print("Pinned float32 Mini assets available.")

def load_characters(folder):
    from kittenml import KittenTTS
    if (folder/"revision.txt").read_text().strip()!=MINI_REVISION:
        raise ValueError("MODEL_REVISION_UNAVAILABLE")
    model=KittenTTS(str(folder),backend="torch",device="cpu")
    if not {"Ananya","Priya"} <= set(model.available_voices.get("hi",[])):
        raise ValueError("CHARACTER_VOICE_UNAVAILABLE")
    if int(model.sample_rate)!=24000: raise ValueError("WRONG_RATE")
    return model

def render_character(model,turn,seed):
    import numpy as np
    import torch
    torch.manual_seed(seed)
    wav=np.asarray(model.generate(turn["text"],language="hi",voice=CAST[turn["who"]],speed=PACE[turn["mood"]]))
    if wav.ndim!=1 or not len(wav) or not np.isfinite(wav).all(): raise ValueError("INVALID_AUDIO")
    check_raw(wav)
    return wav

def soften(wav,gain):
    return wav if gain==1 else [float(v)*gain for v in wav]

def generate(turns,folder,models,narrator_loader=load_model,narrator_render=synthesize_raw,
             character_loader=load_characters,character_render=render_character,write=write_segment,alternate_b=None):
    validate_turns(turns)
    if alternate_b is not None and set(alternate_b)!={i for i,t in enumerate(turns) if t["who"]=="b"}:
        raise ValueError("ALTERNATE_TURN_COVERAGE")
    narration=[(i,t) for i,t in enumerate(turns) if t["who"]=="narrator"]
    directions=performance([(MOODS[t["mood"]],t["text"]) for _,t in narration])
    raw=[None]*len(turns)
    narrator=narrator_loader(folder,models/"narrator")
    for (i,t),(tag,text,gain) in zip(narration,directions):
        (folder/"phase.txt").write_text(f"narrator_turn_{i+1}",encoding="ascii")
        raw[i]=soften(narrator_render(narrator,f"[{tag}] {text}",seed=43+i,max_tokens=700),gain)
    del narrator
    gc.collect()
    (folder/"phase.txt").write_text("character_model_load",encoding="ascii")
    characters=character_loader(models/"mini")
    for i,t in enumerate(turns):
        if t["who"]=="narrator": continue
        (folder/"phase.txt").write_text(f"character_turn_{i+1}",encoding="ascii")
        wav=alternate_b[i] if alternate_b is not None and t["who"]=="b" else character_render(characters,t,43+i)
        check_raw(wav)
        raw[i]=soften(wav,SOFT_GAIN if t["mood"] in ("affection","warm","sad") else 1)
    del characters
    (folder/"phase.txt").write_text("story_headroom",encoding="ascii")
    gain=story_gain(raw)
    paths=[]
    for i,wav in enumerate(raw):
        path=folder/f"turn_{i+1:02d}.wav"
        write(wav,path,gain)
        trim_edges(path)
        check_audio(path)
        paths.append(path)
    (folder/"phase.txt").write_text("story_join",encoding="ascii")
    tmp=folder/"character_story.partial.wav"
    spans=concatenate(paths,tmp)
    if len(spans)!=len(turns) or not 20<=spans[-1]["end"]<=150:
        raise ValueError("MEASURED_STORY_DURATION")
    check_pcm(tmp)
    tmp.replace(folder/"character_story.wav")
    # Private timing aid; no transcript or audio in Git or Actions artifacts.
    manifest={"voices":dict(CAST,b=ALTERNATE_B) if alternate_b is not None else CAST,"turns":[dict(span,who=t["who"],mood=t["mood"]) for t,span in zip(turns,spans)],
              "limitation":"Narrator native expression; character native speed and gentle dynamics, not true emotion or lip-sync."}
    (folder/"timing.json").write_text(json.dumps(manifest),encoding="utf8")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("source","download","generate"))
    p.add_argument("folder",type=Path)
    p.add_argument("--models",type=Path)
    p.add_argument("--alternate-b",type=Path)
    a=p.parse_args()
    os.umask(0o077)
    a.folder.mkdir(parents=True,exist_ok=True)
    try:
        if a.stage=="source": source(a.folder)
        elif a.stage=="download": download(a.models)
        else:
            from contextlib import redirect_stdout,redirect_stderr
            turns=json.loads((a.folder/"story.json").read_text(encoding="utf8"))
            with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
                alternate=None
                if a.alternate_b:
                    import numpy as np
                    alternate={i:np.load(a.alternate_b/f"{i}.npy",allow_pickle=False) for i,t in enumerate(turns) if t["who"]=="b"}
                    for wav in alternate.values():
                        if wav.ndim!=1 or not 0<len(wav)<=24000*40 or not np.isfinite(wav).all():
                            raise ValueError("INVALID_AUDIO")
                generate(turns,a.folder,a.models,alternate_b=alternate)
            print("Complete three-voice story generated and checked.")
    except Exception as exc:
        known={"MANUAL_STORY_MISSING","MANUAL_STORY_INVALID","MODEL_REVISION_UNAVAILABLE","MODEL_FILE_MISSING",
               "CHARACTER_VOICE_UNAVAILABLE","WRONG_RATE","INVALID_AUDIO","RAW_PEAK_UNSAFE","SATURATED_PEAKS",
               "PCM_HEADROOM","MEASURED_STORY_DURATION","VOCODER_LIMIT_CHANGED","ALTERNATE_TURN_COVERAGE"}
        code=str(exc) if isinstance(exc,ValueError) and (str(exc) in known or re.fullmatch(r"MANUAL_ROW_(?:FIELDS_[0-9]+_[0-9]+|LABEL_OR_TEXT_[0-9]+|HINDI_[0-9]+)",str(exc))) else type(exc).__name__
        phase=a.stage
        if a.stage=="generate" and (a.folder/"phase.txt").is_file():
            phase=(a.folder/"phase.txt").read_text(encoding="ascii")
        frames=traceback.extract_tb(exc.__traceback__)[-3:]
        loc=",".join(f"{Path(x.filename).name}:{x.lineno}:{x.name}" for x in frames)
        status=f"{phase}:{code}:{loc}"
        (a.folder/"status.txt").write_text(status,encoding="ascii")
        print("Private dialogue story held:",status)
        sys.exit(1)

if __name__=="__main__": main()
