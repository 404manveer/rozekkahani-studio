"""Basic technical check for the private 15–45 second excerpt, not publishing QA."""
import json
from pathlib import Path
import subprocess
import sys

def check(video, probe):
    data=json.loads(Path(probe).read_text())
    streams=data["streams"]
    duration=float(data["format"]["duration"])
    if not 15<=duration<=45.2 or not any(x["codec_type"]=="audio" for x in streams):
        raise ValueError("DURATION_OR_AUDIO")
    if not any(x["codec_type"]=="video" and x.get("width")==720 and x.get("height")==1280 for x in streams):
        raise ValueError("DIMENSIONS")
    r=subprocess.run(["ffmpeg","-hide_banner","-nostdin","-i",str(video),"-vf",
        "blackdetect=d=0.8:pix_th=0.10","-af","silencedetect=noise=-50dB:d=2.5",
        "-f","null","-"],capture_output=True,text=True,timeout=120)
    if r.returncode or "black_start:" in r.stderr or "silence_start:" in r.stderr:
        raise ValueError("DECODE_BLACK_OR_SILENCE")
    print("Technical excerpt QA passed; acting, words, lip-sync and framing require owner review.")
if __name__=="__main__":
    try: check(*sys.argv[1:])
    except Exception as exc:
        print("Private excerpt QA held:",type(exc).__name__); raise SystemExit(1) from None
