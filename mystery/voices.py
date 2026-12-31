"""Hindi voices for every line (Kokoro, free, offline). usage: voices.py story.json outdir   -> clips + timeline.json"""
import sys, os, json
E2=os.environ.get("ENGINE_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","engine")); sys.path.insert(0,E2)
import numpy as np, soundfile as sf
from pronounce import say
from scipy.signal import resample
V=dict(narrator=("hm_omega",1.13,1.0),man=("hm_psi",1.12,1.0),old_man=("hm_omega",1.05,.88),woman=("hf_alpha",1.10,1.0),old_woman=("hf_beta",1.0,.92),girl=("hf_beta",1.08,1.16),boy=("hf_alpha",1.08,1.13),ghost_child=("hf_beta",.92,1.08),white_lady=("hf_alpha",.9,.8))
def main(story,out):
    mode = os.environ.get("STUDIO_PREVIEW_NARRATOR", "kokoro")
    if mode == "prepared":
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from mystery.independent_narration import PreparedSession
        from mystery.gacrux import VoiceUnavailable, report_failure
        try:
            return render_voices(story, out, PreparedSession(story))
        except VoiceUnavailable as exc:
            raise SystemExit(report_failure(exc)) from None
    if mode == "gacrux":
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from mystery.gacrux import private_session, VoiceUnavailable, report_failure
        try:
            with private_session("evening") as g:
                return render_voices(story, out, g)
        except VoiceUnavailable as exc:
            raise SystemExit(report_failure(exc)) from None
    if mode != "kokoro":
        raise ValueError("unknown narrator mode")
    return render_voices(story, out)


def render_voices(story, out, g=None):
    os.makedirs(out,exist_ok=True); st=json.load(open(story,encoding="utf-8")); ty={n:c["type"] for n,c in st["cast"].items()}; tl=[]; t=0
    if g is not None:
        g.preflight([v["text"] for s in st["shots"] for v in s["voices"]
                     if ty.get(v["who"], "narrator") == "narrator"])
    for i,s in enumerate(st["shots"],1):
        q=.12; clips=[]                                                                           # also for the first line: silence at the start costs viewers
        for j,v in enumerate(s["voices"]):
            who=v["who"]; vo,sp,pit=V[ty.get(who,"narrator")]; p=f"v{i:02d}_{j}.wav"; f=os.path.join(out,p)
            natural = g is not None and ty.get(who,"narrator") == "narrator"
            if natural:
                g.speak(v["text"],f)
            else:
                say(v["text"],f,vo,sp*pit**-1 if pit<1 else sp)
            a,sr=sf.read(f); k=np.nonzero(np.abs(a)>.012)[0]
            if not len(k): raise SystemExit(f"shot {i}: the voice is silent")
            if not natural:
                a=a[max(0,k[0]-400):k[-1]+1400]
                if pit!=1: a=resample(a,int(len(a)/pit))
            elif sr != 24000:
                a=resample(a,round(len(a)*24000/sr)); sr=24000
            if natural: a=a*min(.8/np.max(np.abs(a)),3)
            sf.write(f,a,sr); L=len(a)/sr; clips.append(dict(f=p,t=round(t+q,3),d=round(L,3),who=who)); q+=L+.12
        sc=s["scene"]; d=q+.14; r=dict(n=i)
        if any(a.get("do") in ("raise_lamp","reveal","point","crouch","pull_rope","fall") for a in sc.get("actors",[])) or "door_open" in sc.get("fx",[]): d=max(d+.25,2.5)
        d=round(max(1.9,d),2); tl.append(dict(r,t0=round(t,3),t1=round(t+d,3),clips=clips)); t+=d
    json.dump(tl,open(os.path.join(out,"timeline.json"),"w"),indent=1); print("story seconds:",round(t,1)); return t
if __name__=="__main__": main(*sys.argv[1:3])

