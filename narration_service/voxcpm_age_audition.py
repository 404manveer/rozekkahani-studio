"""Private age-designed Hindi audition; no story generation, cloning or publishing."""
import argparse
import json
import os
from pathlib import Path
import re
import sys

from narration_service.voxcpm_waveform import TARGET, audit_samples, validate_pcm

INFERENCE_TIMESTEPS = 24
CFG_VALUE = 1.6

REPO = "openbmb/VoxCPM2"
REVISION_PREFIX = "7936080"
FILES = ("config.json","model.safetensors","audiovae.pth","tokenizer.json",
         "tokenizer_config.json","special_tokens_map.json","tokenization_voxcpm2.py")
PROFILES = {
    "child": "A natural young Indian girl child voice, about eight years old, native Hindi speaker, bright and innocent, clear words, expressive conversational delivery, never shrill, natural pace",
    "mother": "An adult Indian mother, native Hindi speaker, mature warm resonant voice, natural caring conversational delivery, clear words, unhurried pace",
}

def select(data):
    """Use only neighbouring spoken turns from the existing Meera/Maa story.
    Do not infer a child from an arbitrary character ID.
    """
    cast=data["cast"]
    roles={}
    for key, character in cast.items():
        name=character["name"].casefold()
        description=character["description"].casefold()
        if name=="meera" and re.search(r"\b(child|girl|schoolgirl|kid|[5-9][ -]year|1[0-2][ -]year)\b",description):
            roles[key]="child"
        elif name=="maa" or re.search(r"\b(mother|mom)\b",description):
            roles[key]="mother"
    if sorted(roles.values())!=["child","mother"]:
        raise ValueError("AGE_CAST_UNCONFIRMED")
    turns=data["turns"]
    for i in range(len(turns)-1):
        a,b=turns[i:i+2]
        if a["who"] in roles and b["who"] in roles and a["who"]!=b["who"]:
            result=[{"role":roles[x["who"]],"text":x["text"]} for x in (a,b)]
            if all(isinstance(x["text"],str) and 2<=len(x["text"])<=220 and re.search(r"[\u0900-\u097f]",x["text"]) and not re.search(r"[A-Za-z()<>\[\]]",x["text"]) for x in result):
                return result
    raise ValueError("AGE_NO_ADJACENT_DIALOGUE")

def download(folder):
    from huggingface_hub import HfApi,snapshot_download
    sha=HfApi().model_info(REPO,revision=REVISION_PREFIX,token=False).sha
    if not sha.startswith(REVISION_PREFIX): raise ValueError("AGE_MODEL_REVISION")
    snapshot_download(REPO,revision=sha,local_dir=str(folder),allow_patterns=list(FILES),token=False)
    if any(not (folder/f).is_file() for f in FILES): raise ValueError("AGE_MODEL_FILES")
    print("Pinned public speech model downloaded.")

def synthesize(folder,source,destination):
    # Invoked inside offline non-root Docker. No secrets or host checkout mounted.
    if os.getuid()==0: raise ValueError("AGE_ROOT_FORBIDDEN")
    from contextlib import redirect_stdout,redirect_stderr
    import numpy as np
    import soundfile as sf
    import torch
    from voxcpm import VoxCPM
    rows=json.loads(source.read_text(encoding="utf8"))
    if len(rows)!=2 or {r["role"] for r in rows}!=set(PROFILES): raise ValueError("AGE_SOURCE")
    with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
        model=VoxCPM.from_pretrained(str(folder),device="cpu",optimize=False,load_denoiser=False,local_files_only=True)
        sr=int(model.tts_model.sample_rate)
        if sr!=48000: raise ValueError("AGE_SAMPLE_RATE")
        # Preserve the stock full-size decoder, but verify its actual precision.
        decoder_dtypes={p.dtype for p in model.tts_model.audio_vae.parameters() if p.is_floating_point()}
        if decoder_dtypes != {torch.float32}: raise ValueError("AGE_DECODER_PRECISION")
        clips=[]
        metrics=[]
        for i,row in enumerate(rows):
            torch.manual_seed(42+i)
            wav=np.asarray(model.generate(text="("+PROFILES[row["role"]]+")"+row["text"],cfg_value=CFG_VALUE,inference_timesteps=INFERENCE_TIMESTEPS),dtype=np.float32)
            if wav.ndim!=1: raise ValueError("AGE_INVALID_WAVE")
            metrics.append({"role":row["role"],**audit_samples(wav,sr)})
            clips.append(wav)
        peak=max(float(np.max(np.abs(x))) for x in clips)
        out=np.concatenate([clips[0],np.zeros(round(.16*sr),np.float32),clips[1]])*min(1,TARGET/peak)
        sf.write(str(destination),out,sr,subtype="PCM_24")
        delivered=validate_pcm(destination,len(out))
        destination.with_suffix(".qa.json").write_text(json.dumps({"inference_timesteps":INFERENCE_TIMESTEPS,"cfg_value":CFG_VALUE,"decoder":"float32","raw_turns":metrics,"delivered":delivered,"perceptual_quality":"UNVERIFIED"},indent=2),encoding="utf8")
    print("High-detail native 48 kHz dialogue passed signal checks; listening remains unverified.")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("source","download","synthesize"))
    p.add_argument("path",type=Path)
    p.add_argument("--source",type=Path)
    p.add_argument("--dest",type=Path)
    a=p.parse_args()
    os.umask(0o077)
    try:
        if a.stage=="source":
            from narration_service.morning_dialogue import decode_private_json
            data=decode_private_json(os.environ.pop("STUDIO_MORNING_DIALOGUE",""))
            a.path.write_text(json.dumps(select(data),ensure_ascii=False),encoding="utf8")
            print("Private two-turn source selected.")
        elif a.stage=="download": download(a.path)
        else: synthesize(a.path,a.source,a.dest)
    except Exception as exc:
        code=str(exc) if re.fullmatch(r"AGE_[A-Z_]+",str(exc)) else type(exc).__name__
        if a.stage=="source": a.path.with_suffix(".status").write_text(code,encoding="ascii")
        elif a.stage=="synthesize" and a.dest: a.dest.parent.joinpath("status.txt").write_text(code,encoding="ascii")
        print("Voice audition held:",code)
        return 1
    return 0
if __name__=="__main__": raise SystemExit(main())
