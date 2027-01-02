"""Offline Kokoro Hindi stock voice audition, age suitability is unverified."""
import argparse
from contextlib import redirect_stdout, redirect_stderr
import json
import os
from pathlib import Path
import re
from narration_service.kitten_audio_quality import check_raw, story_gain

REPO="hexgrad/Kokoro-82M"
REVISION="70bb171837b48bc81a57a8f5d63ea1e655c54ab6"
VOICE="hf_beta"
FILES=("config.json","kokoro-v1_0.pth","voices/hf_beta.pt")
RATE=24000

def download(folder):
    from huggingface_hub import snapshot_download,HfApi
    if HfApi().model_info(REPO,revision=REVISION,token=False).sha!=REVISION:
        raise ValueError("KOKORO_REVISION")
    snapshot_download(REPO,revision=REVISION,local_dir=str(folder),allow_patterns=list(FILES),token=False)
    if not all((folder/f).is_file() for f in FILES): raise ValueError("KOKORO_MISSING")
    print("Pinned Kokoro weights and stock Hindi voice available.")

def render(folder,source,out):
    if os.getuid()==0: raise ValueError("KOKORO_ROOT")
    import torch
    import soundfile as sf
    import numpy as np
    from kokoro import KModel,KPipeline
    from loguru import logger
    rows=json.loads(source.read_text(encoding="utf8"))
    if not isinstance(rows,dict) or not 2<=len(rows)<=18: raise ValueError("KOKORO_SOURCE")
    logger.remove()
    with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
        torch.set_num_threads(4)
        model=KModel(repo_id=REPO,config=str(folder/"config.json"),model=str(folder/"kokoro-v1_0.pth")).to("cpu").eval()
        pipe=KPipeline(lang_code="h",repo_id=REPO,model=model,device="cpu")
        pack=torch.load(folder/"voices/hf_beta.pt",map_location="cpu",weights_only=True)
        raw={}
        for key,line in rows.items():
            if not re.fullmatch(r"[0-9]{1,2}",key) or not isinstance(line,str) or not 2<=len(line)<=220 or not re.search(r"[\u0900-\u097f]",line):
                raise ValueError("KOKORO_LINE")
            ps,_=pipe.g2p(line)
            if not ps or len(ps)>510: raise ValueError("KOKORO_PHONEME_LENGTH")
            torch.manual_seed(43+int(key))
            with torch.inference_mode():
                results=list(pipe(line,voice=pack,speed=.95,split_pattern=None))
            if len(results)!=1 or results[0].audio is None:
                raise ValueError("KOKORO_TURN_COUNT")
            wav=results[0].audio.detach().cpu().float().numpy()
            if wav.ndim!=1 or not RATE*.3<=len(wav)<=RATE*30: raise ValueError("KOKORO_DURATION")
            check_raw(wav)
            raw[key]=wav
        gain=story_gain(list(raw.values()))
        for key,wav in raw.items():
            sf.write(str(out/f"{int(key)+1:02d}.wav"),wav*gain,RATE,subtype="PCM_16")
    print("All child-candidate turns rendered, no pitch processing.")

def main():
    import traceback
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("download","render"));p.add_argument("folder",type=Path)
    p.add_argument("--source",type=Path);p.add_argument("--out",type=Path)
    a=p.parse_args()
    try:
        if a.stage=="download": download(a.folder)
        else: render(a.folder,a.source,a.out)
    except Exception as exc:
        code=str(exc) if re.fullmatch(r"(KOKORO_[A-Z_]+|RAW_PEAK_UNSAFE|SATURATED_PEAKS|INVALID_AUDIO)",str(exc)) else type(exc).__name__
        if a.out and a.out.is_dir():
            (a.out/"status.txt").write_text(code,encoding="ascii")
        loc=traceback.extract_tb(exc.__traceback__)[-1]
        print("Kokoro audition held:",code,Path(loc.filename).name,loc.lineno)
        return 1
    return 0
if __name__=="__main__": raise SystemExit(main())
