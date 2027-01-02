"""Private local audition of a different native Hindi timbre, not a production backend."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys

REPO="Oomni/mithi-v2-flash"
REVISION_PREFIX="1fc0dd6"
VOICE="vaidehi"

def download(folder):
    from huggingface_hub import HfApi, snapshot_download
    sha=HfApi().model_info(REPO,revision=REVISION_PREFIX,token=False).sha
    if not sha.startswith(REVISION_PREFIX):
        raise ValueError("MITHI_REVISION_CHANGED")
    snapshot_download(repo_id=REPO,revision=sha,local_dir=str(folder),
                      allow_patterns=["run.py","config.json","*.safetensors","indic_encoder/**","LICENSE*"],token=False)
    for file in ("run.py","config.json","decoder.safetensors","writer.safetensors","voices.safetensors"):
        if not (folder/file).is_file(): raise ValueError("MITHI_FILE_MISSING")

def synthesize(folder, source, dest):
    import numpy as np
    import torch
    spec=importlib.util.spec_from_file_location("mithi_local",folder/"run.py")
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    model=module.Mithi(device="cpu")
    rows=json.loads(source.read_text(encoding="utf8"))
    for key,text in rows.items():
        if not key.isdecimal() or not isinstance(text,str): raise ValueError("MITHI_TURN_INVALID")
        torch.manual_seed(43+int(key))
        wav=model.synthesize(text,lang="hi",voice=VOICE,seed=43+int(key))
        if hasattr(wav,"detach"): wav=wav.detach().cpu().float().numpy()
        wav=np.asarray(wav,dtype=np.float32)
        if wav.ndim!=1 or not 0<len(wav)<=24000*40 or not np.isfinite(wav).all():
            raise ValueError("MITHI_INVALID_AUDIO")
        np.save(dest/f"{key}.npy",wav,allow_pickle=False)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("download","synthesize"))
    p.add_argument("folder",type=Path)
    p.add_argument("--source",type=Path)
    p.add_argument("--dest",type=Path)
    a=p.parse_args()
    os.umask(0o077)
    try:
        if a.stage=="download": download(a.folder)
        else:
            from contextlib import redirect_stdout,redirect_stderr
            with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
                synthesize(a.folder,a.source,a.dest)
        print("Mithi local "+a.stage+" complete.")
    except Exception as exc:
        print("Mithi local "+a.stage+" held: "+type(exc).__name__)
        sys.exit(1)

if __name__=="__main__": main()
