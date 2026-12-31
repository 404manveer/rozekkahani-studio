"""Private real-frame checks; unknown anatomy/framing is never a pass."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from PIL import Image
from . import validate_images as V

CHECKS={"anatomy","framing"}

def classify(ans):
    if not isinstance(ans,dict): return "UNVERIFIED"
    vals=[ans.get(k) for k in CHECKS]
    if any(v is False for v in vals): return "FAIL"
    if all(v is True for v in vals): return "PASS"
    return "UNVERIFIED"

def run(video,report,out):
    shots=json.loads(Path(report).read_text())["shots"]
    results=[]
    for s in shots:
        if s.get("outro"): continue
        t0,t1=s["span"]
        status="UNVERIFIED"
        with tempfile.TemporaryDirectory() as tmp:
            try:
                sheet=Image.new("RGB",(900,534))
                for i,f in enumerate((.15,.5,.85)):
                    path=Path(tmp)/f"{i}.jpg"
                    subprocess.run(["ffmpeg","-v","error","-ss",str(t0+(t1-t0)*f),"-i",video,
                                    "-frames:v","1","-vf","scale=300:534",str(path)],check=True,timeout=25)
                    with Image.open(path) as im: sheet.paste(im,(i*300,0))
                path=Path(tmp)/"frames.jpg"; sheet.save(path,quality=90)
                ans,_=V.ask(str(path),"""These are three sampled consecutive frames of one animated shot.
Check every visible human in all three frames for extra arms/hands, fused/duplicate limbs,
impossible anatomy, accidentally cut-off head or hair, frame-edge clipping and excessive framing.
Do not confuse intentionally hidden limbs with missing limbs. Return JSON only:
{"anatomy":true|false|null,"framing":true|false|null}. True only if clear in all samples;
false if any visible defect; null if uncertain. Object-only shots may pass if no issue visible.""")
                status=classify(ans)
            except Exception:
                pass
        results.append({"shot":s["shot"]+1,"status":status})
    outcome="FAIL" if any(r["status"]=="FAIL" for r in results) else "PASS" if results and all(r["status"]=="PASS" for r in results) else "UNVERIFIED"
    Path(out).write_text(json.dumps({"status":outcome,"sampled_only":True,"shots":results},indent=2))
    return outcome

if __name__=="__main__":
    print("Private sampled visual quality:",run(*sys.argv[1:]))
