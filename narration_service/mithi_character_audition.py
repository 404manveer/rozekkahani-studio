"""Private local audition of a different native Hindi timbre, not a production backend."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import traceback
import tempfile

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

def verify_sandbox(expected_uid, expected_gid, status=None):
    """Fail before loading third-party code unless privileges are fully removed."""
    if expected_uid is None or expected_gid is None or expected_uid==0 or expected_gid==0:
        raise ValueError("MITHI_EXPECTED_UNPRIVILEGED_ID")
    if os.getresuid()!=(expected_uid,)*3 or os.getresgid()!=(expected_gid,)*3:
        raise ValueError("MITHI_UID_GID_MISMATCH")
    if set(os.getgroups())-{expected_gid}: raise ValueError("MITHI_SUPPLEMENTARY_GROUPS")
    if status is None: status=Path("/proc/self/status").read_text()
    fields=dict(line.split(":",1) for line in status.splitlines() if ":" in line)
    if any(int(fields.get(k,"1").strip(),16) for k in ("CapInh","CapPrm","CapEff","CapBnd","CapAmb")):
        raise ValueError("MITHI_CAPABILITIES_REMAIN")
    if fields.get("NoNewPrivs","").strip()!="1":
        raise ValueError("MITHI_NO_NEW_PRIVS_MISSING")
    print("Verified unprivileged inference, no remaining Linux capabilities.")

def verify_temp_mounts(mountinfo=None, temp_path=None):
    """Phonemizer dlopens a copied shared library from tempfile.TemporaryDirectory."""
    if mountinfo is None: mountinfo=Path("/proc/self/mountinfo").read_text()
    if temp_path is None: temp_path=tempfile.gettempdir()
    mounts={}
    for line in mountinfo.splitlines():
        left,sep,right=line.partition(" - ")
        fields=left.split()
        if sep and len(fields)>=6 and right.split():
            mounts[fields[4]]=(right.split()[0],set(fields[5].split(",")))
    for path,executable in (("/tmp",False),("/phonemizer-tmp",True)):
        fs,options=mounts.get(path,("",set()))
        if fs!="tmpfs" or not {"rw","nosuid","nodev"}<=options or ("noexec" in options)==executable:
            raise ValueError("MITHI_TEMP_MOUNT_POLICY")
    if temp_path!="/phonemizer-tmp": raise ValueError("MITHI_TEMP_PATH_MISMATCH")
    print("Verified restricted executable tmpfs for phonemizer shared library.")

def synthesize(folder, source, dest):
    import numpy as np
    import torch
    (dest/"diagnostic.txt").write_text("MITHI_MODEL_LOAD_INCOMPLETE")
    spec=importlib.util.spec_from_file_location("mithi_local",folder/"run.py")
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    model=module.Mithi(device="cpu")
    (dest/"diagnostic.txt").write_text("MITHI_SYNTHESIS_INCOMPLETE")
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

def public_probe(folder, dest):
    """Same inference path, no private inputs or secrets; full traceback is safe here."""
    source=dest/"public_probe.json"
    source.write_text(json.dumps({"0":"नमस्ते।"},ensure_ascii=False),encoding="utf8")
    synthesize(folder,source,dest)
    import numpy as np
    wav=np.load(dest/"0.npy",allow_pickle=False)
    if len(wav)<2400 or float(np.max(np.abs(wav)))<0.001:
        raise ValueError("MITHI_PROBE_SILENT")
    print(f"Public Hindi probe passed: {len(wav)} samples, peak {float(np.max(np.abs(wav))):.4f}")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("download","synthesize","probe"))
    p.add_argument("folder",type=Path)
    p.add_argument("--source",type=Path)
    p.add_argument("--dest",type=Path)
    p.add_argument("--expected-uid",type=int)
    p.add_argument("--expected-gid",type=int)
    a=p.parse_args()
    os.umask(0o077)
    try:
        if a.stage=="download": download(a.folder)
        elif a.stage=="probe":
            verify_sandbox(a.expected_uid,a.expected_gid)
            verify_temp_mounts()
            public_probe(a.folder,a.dest)
        else:
            (a.dest/"diagnostic.txt").write_text("MITHI_PREFLIGHT_INCOMPLETE")
            verify_sandbox(a.expected_uid,a.expected_gid)
            verify_temp_mounts()
            from contextlib import redirect_stdout,redirect_stderr
            with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
                synthesize(a.folder,a.source,a.dest)
        print("Mithi local "+a.stage+" complete.")
    except Exception as exc:
        if a.stage=="synthesize" and a.dest and a.dest.is_dir():
            diagnostic=a.dest/"diagnostic.txt"
            previous=diagnostic.read_text() if diagnostic.is_file() else "MITHI_PREFLIGHT_INCOMPLETE"
            phase=previous.rsplit("_",1)[0]
            if phase not in ("MITHI_PREFLIGHT","MITHI_MODEL_LOAD","MITHI_SYNTHESIS","MITHI_VALIDATION"): phase="MITHI_VALIDATION"
            diagnostic.write_text(phase+"_"+type(exc).__name__)
        if a.stage=="probe":
            traceback.print_exc()
        print("Mithi local "+a.stage+" held: "+type(exc).__name__)
        sys.exit(1)

if __name__=="__main__": main()
