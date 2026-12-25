import sys,os,json; sys.path.insert(0,os.environ["ENGINE_DIR"])
from pipeline import tts; import soundfile as sf,numpy as np
from scipy.signal import resample
st=json.load(open("story.json")); tl=[]; t=0
EX={1:.2,5:.5,6:.5,8:.4,10:.4,12:.4,13:.2,15:.4,16:.4,18:.3,19:2.7}
for s in st["shots"]:
    q=.3 if s["n"]==1 else .12; clips=[]
    for j,(v,x) in enumerate(s["voices"]):
        p=f"v{s['n']:02d}_{j}.wav"; tts.kokoro(x,p,voice="hf_beta" if v=="girl" else v,speed=1.13 if v=="hm_omega" else 1.12,lang="hi"); a,sr=sf.read(p)
        i=np.nonzero(np.abs(a)>.012)[0]; a=a[max(0,i[0]-400):i[-1]+1400]
        if v=="girl": a=resample(a,int(len(a)/1.16))
        sf.write(p,a,sr); L=len(a)/sr; clips.append(dict(f=p,t=round(t+q,3),d=round(L,3),v=v)); q+=L+.12
    d=round(max(1.9,q+.04+EX.get(s["n"],0)),2); tl.append(dict(n=s["n"],t0=round(t,3),t1=round(t+d,3),clips=clips)); t+=d
json.dump(tl,open("timeline.json","w"),indent=1); print("total",round(t,2)); print([(x["n"],round(x["t1"]-x["t0"],2)) for x in tl])
