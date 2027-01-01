"""Audition orchestration; depend on the backend contract, not SDKs."""
from contextlib import redirect_stdout, redirect_stderr
import json
import os
from pathlib import Path
import time
from .contracts import Backend, Reference, STYLES
from .source import load_source
from narration_service.backend import check_audio

def execute(backend: Backend, root: Path, source: Path, revision: str, device: str):
    anchor,samples=load_source(source)
    directory=root/backend.name
    directory.mkdir(mode=0o700,parents=True,exist_ok=False)
    reference_wav=root/"new-synthetic-reference.wav"
    origin=root/"reference-origin.txt"
    mode=backend.reference_mode
    if mode not in {"design","preset","clone"}:
        raise ValueError("INVALID_REFERENCE_MODE")
    if mode=="design" or (mode=="preset" and not reference_wav.exists()):
        temp=directory/"anchor.partial.wav"
        try:
            backend.synthesize(anchor,temp,None)
            check_audio(temp)
            temp.replace(reference_wav)
            origin.write_text(backend.name,encoding="ascii")
        except Exception:
            temp.unlink(missing_ok=True)
            if mode=="design":
                raise
    reference=None
    if mode in {"design","clone"}:
        if not reference_wav.is_file() or not origin.is_file():
            raise ValueError("NEW_REFERENCE_REQUIRED")
        check_audio(reference_wav)
        reference=Reference(reference_wav,anchor.text)
    results=[]
    for sample in samples:
        started=time.monotonic()
        path=directory/f"{sample.style}.wav"
        try:
            backend.synthesize(sample,path,reference)
            duration=check_audio(path)
            results.append({"style":sample.style,"status":"OWNER_LISTENING_REQUIRED","seconds":round(duration,2),
                "generation_seconds":round(time.monotonic()-started,2),"text":sample.text})
        except Exception:
            path.unlink(missing_ok=True)
            results.append({"style":sample.style,"status":"SYNTHESIS_OR_AUDIO_HOLD"})
    report={"model":backend.name,"revision":revision,"device":device,"explicit_style_control":backend.style_control,
        "available_genres":[s.style for s in samples],"missing_genres":[s for s in STYLES if s not in {v.style for v in samples}],
        "reference": "built-in preset; no reference used" if mode=="preset" else origin.read_text(),
        "voice_preset":getattr(backend,"voice",None),
        "status":"OWNER_LISTENING_REQUIRED" if any(r["status"]=="OWNER_LISTENING_REQUIRED" for r in results) else "NO_VALID_AUDIO",
        "checks":results,"limitation":"PCM checks only; no claim of pronunciation, completeness, emotion or voice approval."}
    (directory/"report.json").write_text(json.dumps(report,ensure_ascii=False),encoding="utf-8")
    return report

def run(name,root,source,model_path,device):
    from .providers import BACKENDS
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    # Never read the obsolete recording or send source text to third-party APIs.
    for key in ("DADI_VOICE_REFERENCE","HF_TOKEN","BOT_TOKEN","STUDIO_D1_TOKEN","CF_API_TOKEN","GEMINI_API_KEY"):
        os.environ.pop(key,None)
    with open(os.devnull,"w") as quiet, redirect_stdout(quiet),redirect_stderr(quiet):
        backend=BACKENDS[name](model_path,device)
        report=execute(backend,root,source,(model_path/"revision.txt").read_text().strip(),device)
    print(f"{name}: {report['status']}; {sum(v['status']=='OWNER_LISTENING_REQUIRED' for v in report['checks'])} playable samples")
    return report["status"]!="NO_VALID_AUDIO"
