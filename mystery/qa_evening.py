"""Checks the REAL finished file before it may post by itself. usage: qa_evening.py final.mp4 story.json report.txt WORKDIR -> exit 0 pass, 1 fail
WORKDIR holds timeline.json and the voice clips; without it nobody can say whether the voice is there, so the reel waits for the owner"""
import sys, json, subprocess, re, numpy as np, cv2
def main(v,story,rep,work=None):
    st=json.load(open(story,encoding="utf-8")); F=[]; p=json.loads(subprocess.run(["ffprobe","-v","error","-show_entries","format=duration:stream=codec_type,width,height,r_frame_rate","-of","json",v],capture_output=True,text=True).stdout); d=float(p["format"]["duration"]); vs=[s for s in p["streams"] if s["codec_type"]=="video"]; au=[s for s in p["streams"] if s["codec_type"]=="audio"]
    if not 40<=d<=89: F.append(f"length {d:.0f}s is outside 40 to 89 seconds")
    if not vs or (vs[0]["width"],vs[0]["height"])!=(1080,1920): F.append("not 1080x1920")
    if not au: F.append("no sound")
    c=cv2.VideoCapture(v); prev=None; still=dark=n=run=0; worst=0
    while True:
        ok,f=c.read()
        if not ok: break
        n+=1
        if n%6: continue
        g=cv2.cvtColor(cv2.resize(f,(90,160),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY).astype(np.int16); run=run+1 if g.mean()<7 else 0; worst=max(worst,run); still+=prev is not None and np.abs(g-prev).mean()<.05; prev=g
    if n<d*28: F.append(f"only {n} frames")
    if worst*.2>1.4: F.append(f"black picture for {worst*.2:.1f}s")
    if still>n/6*.25: F.append("the picture stands still too often")
    e=subprocess.run(["ffmpeg","-hide_banner","-i",v,"-af","silencedetect=noise=-50dB:d=2.5,ebur128=framelog=quiet","-f","null","-"],capture_output=True,text=True).stderr
    if "silence_start" in e: F.append("more than 2.5 s of silence")
    m=re.findall(r"I:\s+(-?[\d.]+) LUFS",e); lu=float(m[-1]) if m else -99
    if not -26<=lu<=-11: F.append(f"loudness {lu} LUFS")
    try: import qa_sound; F+=qa_sound.check(v,work,st)[0][:4] if work else ["the voice was not checked"]
    except Exception as e: F.append(f"the voice could not be checked ({type(e).__name__})")
    open(rep,"w").write("PASS" if not F else "FAIL: "+"; ".join(F)); print(open(rep).read(),f"({d:.1f}s, {lu} LUFS)"); return 1 if F else 0
if __name__=="__main__": sys.exit(main(*sys.argv[1:5]))
