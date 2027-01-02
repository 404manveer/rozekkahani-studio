"""Private, bounded Kitten-TTS 2 expressive Hindi audition. No hosted inference or clone."""
import argparse
from contextlib import redirect_stdout, redirect_stderr
import json
import os
from pathlib import Path
import re
import sys
import traceback

from narration_service.backend import check_audio
from narration_service.kitten_audio_quality import allow_unclipped_output, check_raw, story_gain, check_pcm
from narration_service.speech_primitives import lines

MODEL = "KittenML/kitten-tts-2"
MODEL_REVISION = "c93cb7c271baa51d9ae8204d5277988906f235a2"
VOCODER_REPO = "ResembleAI/chatterbox-turbo"
VOCODER_FILE = "s3gen_meanflow.safetensors"
VOICE = "Hindi"
DECODER = "default"
ORDER = (("anger", "angry"), ("affection", "tender"))
PATTERNS = ("config.json", "LICENSE*", "README.md", "lm/*.json", "lm/*.txt",
            "lm/model-tl2-emb4.safetensors", "voices/**", "speaker/**")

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

def vocoder_cache(folder, *, offline):
    """Upstream S3Codec requests this exact repo/file at the default revision.
    Use one explicit cache for the online prefetch and offline model constructor.
    """
    from huggingface_hub import hf_hub_download
    path = Path(hf_hub_download(repo_id=VOCODER_REPO,filename=VOCODER_FILE,
        cache_dir=str(folder/"hub-cache"),revision="main",token=False,local_files_only=offline))
    if not path.is_file() or path.stat().st_size==0:
        raise ValueError("VOCODER_MISSING")
    return path

def download(folder):
    from huggingface_hub import HfApi, snapshot_download
    sha = HfApi().model_info(MODEL, revision=MODEL_REVISION, token=False).sha
    if sha != MODEL_REVISION:
        raise ValueError("MODEL_REVISION_UNAVAILABLE")
    snapshot_download(repo_id=MODEL, revision=sha, local_dir=str(folder),
                      allow_patterns=list(PATTERNS), token=False)
    for name in ("config.json", "lm/model-tl2-emb4.safetensors", "voices/voices.json"):
        if not (folder/name).is_file():
            raise ValueError("MODEL_FILE_MISSING")
    # The default flow and vocoder are in the separate Chatterbox checkpoint.
    # A local Kitten snapshot alone is not an offline install.
    cached = vocoder_cache(folder,offline=False)
    offline = vocoder_cache(folder,offline=True)
    if cached != offline:
        raise ValueError("VOCODER_CACHE_MISMATCH")
    print("Verified public S3Gen vocoder cache revision:",cached.parent.name)
    (folder/"revision.txt").write_text(sha,encoding="ascii")
    print(f"Kitten TTS 2 immutable audition snapshot: {sha}")

def load_model(folder, model_path):
    from kittenml import KittenTTS
    import torch
    if (model_path/"revision.txt").read_text().strip()!=MODEL_REVISION:
        raise ValueError("MODEL_REVISION_UNAVAILABLE")
    torch.set_num_threads(min(4,os.cpu_count() or 1))
    (folder/"phase.txt").write_text("vocoder_preflight",encoding="ascii")
    vocoder_cache(model_path,offline=True)
    (folder/"phase.txt").write_text("model_load",encoding="ascii")
    model=KittenTTS(str(model_path),device="cpu",weights="emb4",decoder=DECODER,
                    cache_dir=str(model_path/"hub-cache"))
    if VOICE not in model.available_voices:
        raise ValueError("HINDI_VOICE_UNAVAILABLE")
    allow_unclipped_output(model)
    return model

def synthesize_raw(model, text, *, seed, max_tokens):
    import numpy as np
    import torch
    torch.manual_seed(seed)
    wav=np.asarray(model.generate(text,voice=VOICE,normalize=False,
                                  preset="expressive",max_new_tokens=max_tokens))
    if wav.ndim!=1 or not len(wav) or not np.isfinite(wav).all():
        raise ValueError("INVALID_AUDIO")
    if int(model.sample_rate)!=24000:
        raise ValueError("WRONG_RATE")
    check_raw(wav)
    return wav

def write_segment(wav, path, gain):
    import numpy as np
    import soundfile as sf
    tmp=path.with_suffix(".partial.wav")
    sf.write(str(tmp),np.asarray(wav)*gain,24000,subtype="PCM_16")
    check_audio(tmp)
    check_pcm(tmp)
    tmp.replace(path)

def render_segment(model, text, path, *, seed, max_tokens):
    wav=synthesize_raw(model,text,seed=seed,max_tokens=max_tokens)
    write_segment(wav,path,story_gain([wav]))

def synthesize(story, folder, model_path):
    direction=prompts(story)
    model=load_model(folder,model_path)
    for i,(label,text) in enumerate(direction,1):
        (folder/"phase.txt").write_text("generate_"+label,encoding="ascii")
        render_segment(model,text,folder/f"{label}.wav",seed=42+i,max_tokens=350)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("download","synthesize","story","story-expression"))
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
                if a.stage in ("story","story-expression"):
                    from narration_service.kitten_ternary_story import generate
                    generate(story,a.folder,a.model,refine=a.stage=="story-expression")
                else:
                    synthesize(story,a.folder,a.model)
            print("Private Kitten TTS 2 audio generated and technically checked.")
    except Exception as exc:
        known={"MODEL_REVISION_UNAVAILABLE","MODEL_FILE_MISSING","HINDI_VOICE_UNAVAILABLE",
               "VOCODER_MISSING","VOCODER_CACHE_MISMATCH","INVALID_AUDIO","WRONG_RATE","OWNER_SCENE_REQUIRED","EMOTION_NOT_UNIQUE","INVALID_DIALOGUE_MARKUP","VOCODER_LIMIT_CHANGED","RAW_PEAK_UNSAFE","SATURATED_PEAKS","PCM_HEADROOM","WORD_COVERAGE"}
        code=str(exc) if isinstance(exc,ValueError) and str(exc) in known else type(exc).__name__
        phase=a.stage
        if a.stage in ("synthesize","story","story-expression") and (a.folder/"phase.txt").is_file():
            phase=(a.folder/"phase.txt").read_text(encoding="ascii")
        # Only static source basename, line and function. No raw traceback, paths,
        # exception message, input text, reference prompt or connection credentials.
        frames=traceback.extract_tb(exc.__traceback__)
        locations=[]
        for item in frames[-5:]:
            name=Path(item.filename).name
            fn=item.name
            if re.fullmatch(r"[A-Za-z0-9_.-]+",name) and re.fullmatch(r"[A-Za-z0-9_<>]+",fn):
                locations.append(f"{name}:{item.lineno}:{fn}")
        location=",".join(locations)
        result=f"{phase}:{code}"+(":"+location if location else "")
        (a.folder/"status.txt").write_text(result,encoding="ascii")
        print("Private Kitten TTS 2 held:",result)
        sys.exit(1)
if __name__=="__main__": main()
