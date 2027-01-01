"""Private, bounded Kitten-TTS 2 expressive Hindi audition. No hosted inference or clone."""
import argparse
from contextlib import redirect_stdout, redirect_stderr
import json
import os
from pathlib import Path
import re
import sys

from narration_service.backend import check_audio
from mystery.dialogue_rehearsal import lines

MODEL = "KittenML/kitten-tts-2"
VOICE = "Hindi"
ORDER = (("anger", "angry"), ("affection", "tender"))
PATTERNS = ("config.json", "LICENSE*", "README.md", "lm/*.json", "lm/*.txt",
            "lm/model-tl2-emb4.safetensors", "voices/**", "speaker/**",
            "decoders/student_w4.pt")

def prompts(story):
    if story.get("manual_rehearsal") is not True:
        raise ValueError("OWNER_SCENE_REQUIRED")
    result = []
    for emotion, tag in ORDER:
        candidates = [v for v in lines(story["shots"]) if v.get("emotion")==emotion]
        if len(candidates)!=1:
            raise ValueError("EMOTION_NOT_UNIQUE")
        text = candidates[0]["text"]
        if not isinstance(text,str) or not re.search(r"[\u0900-\u097f]",text) or len(text)>220 or any(c in text for c in "[]<>()"):
            raise ValueError("INVALID_DIALOGUE_MARKUP")
        result.append((emotion, f"[{tag}] {text}"))
    return result

def download(folder):
    from huggingface_hub import HfApi, snapshot_download
    sha = HfApi().model_info(MODEL, token=False).sha
    if not sha or not re.fullmatch(r"[a-f0-9]{40}",sha):
        raise ValueError("MODEL_REVISION_UNAVAILABLE")
    snapshot_download(repo_id=MODEL, revision=sha, local_dir=str(folder),
                      allow_patterns=list(PATTERNS), token=False)
    for name in ("config.json", "lm/model-tl2-emb4.safetensors", "voices/voices.json", "decoders/student_w4.pt"):
        if not (folder/name).is_file():
            raise ValueError("MODEL_FILE_MISSING")
    (folder/"revision.txt").write_text(sha,encoding="ascii")
    print(f"Kitten TTS 2 immutable audition snapshot: {sha}")

def synthesize(story, folder, model_path):
    from kittenml import KittenTTS
    import numpy as np
    import soundfile as sf
    import torch
    direction = prompts(story)
    if not re.fullmatch(r"[a-f0-9]{40}",(model_path/"revision.txt").read_text().strip()):
        raise ValueError("MODEL_REVISION_UNAVAILABLE")
    torch.set_num_threads(min(4,os.cpu_count() or 1))
    model=KittenTTS(str(model_path),device="cpu",weights="emb4",decoder="student_w4")
    if VOICE not in model.available_voices:
        raise ValueError("HINDI_VOICE_UNAVAILABLE")
    for i,(label, text) in enumerate(direction,1):
        # No speaker cloning, forced alignment, audio pitch shifting or rewriting.
        torch.manual_seed(42+i)
        wav=np.asarray(model.generate(text,voice=VOICE,normalize=False,
                                      preset="expressive",max_new_tokens=350))
        if wav.ndim!=1 or not len(wav) or not np.isfinite(wav).all():
            raise ValueError("INVALID_AUDIO")
        if int(model.sample_rate)!=24000:
            raise ValueError("WRONG_RATE")
        tmp=folder/f"{label}.partial.wav"
        path=folder/f"{label}.wav"
        sf.write(str(tmp),wav,24000,subtype="PCM_16")
        check_audio(tmp)
        tmp.replace(path)  # only completed and checked files are eligible for private delivery

def main():
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("download","synthesize"))
    p.add_argument("folder",type=Path)
    p.add_argument("--model",type=Path,required=True)
    a=p.parse_args()
    os.umask(0o077)
    a.folder.mkdir(parents=True,exist_ok=True)
    try:
        if a.stage=="download": download(a.model)
        else:
            story=json.loads((a.folder/"story.json").read_text(encoding="utf8"))
            # Inference libraries may print private words. Never put raw output in CI logs.
            with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
                synthesize(story,a.folder,a.model)
            print("Private Kitten TTS 2 audio generated and technically checked.")
    except Exception as exc:
        known={"MODEL_REVISION_UNAVAILABLE","MODEL_FILE_MISSING","HINDI_VOICE_UNAVAILABLE",
               "INVALID_AUDIO","WRONG_RATE","OWNER_SCENE_REQUIRED","EMOTION_NOT_UNIQUE","INVALID_DIALOGUE_MARKUP"}
        code=str(exc) if isinstance(exc,ValueError) and str(exc) in known else type(exc).__name__
        (a.folder/"status.txt").write_text(a.stage+":"+code,encoding="ascii")
        print("Private Kitten TTS 2 held:",a.stage,code)
        sys.exit(1)
if __name__=="__main__": main()
