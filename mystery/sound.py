"""Wind, crickets, footsteps, creaks, heartbeat, thunder and the scare: all made by code, placed from the story file. No transition whoosh.
usage: sound.py story.json workdir -> workdir/mix.wav"""
import sys, os, json, numpy as np, soundfile as sf
from scipy.signal import butter,sosfilt,resample_poly
def main(story,wd):
    sr=48000; st=json.load(open(story,encoding="utf-8")); TL=json.load(open(os.path.join(wd,"timeline.json"))); END=TL[-1]["t1"]; N=int(END*sr); T=np.arange(N)/sr; r=np.random.default_rng(1); m=np.zeros(N); X=np.zeros(N)
    f=lambda x,lo,hi:sosfilt(butter(2,[lo,hi],"band",fs=sr,output="sos"),x); E=lambda d:np.arange(int(d*sr))/sr; env=lambda a,b,i=.5,o=.5:np.clip((T-a)/i,0,1)*np.clip((b-T)/o,0,1)
    def add(x,t,g=1,B=None):
        B=m if B is None else B; i=max(0,int(t*sr)); n=min(len(x),N-i)
        if n>0: B[i:i+n]+=g*x[:n]
    def step(): u=E(.16); return (np.sin(2*np.pi*78*u)*.6+f(r.standard_normal(len(u)),300,2200)*.5)*np.exp(-u*38)
    def hit(t,g): u=E(1.8); add((np.sin(2*np.pi*(46+30*np.exp(-u*9))*u)*np.exp(-u*2.2)+.25*f(r.standard_normal(len(u)),200,1500)*np.exp(-u*3)),t,g)
    w=f(r.standard_normal(N),180,700); m+=.17*w/np.abs(w).max()*(1+.6*np.sin(2*np.pi*.17*T)); cr=f(np.sin(2*np.pi*4300*T)*(np.sin(2*np.pi*31*T)>0)*(np.sin(2*np.pi*1.3*T)>.2),3500,5200)*.012
    dr=np.sin(2*np.pi*55*T)+.7*np.sin(2*np.pi*58.3*T)+.4*np.sin(2*np.pi*82.5*T); hi=np.sin(2*np.pi*(1180+8*np.sin(2*np.pi*5*T))*T)+np.sin(2*np.pi*1251*T); B=st["beats"]; fr=B["final_reveal"]["shot"]; fst=B["first_reveal"]["shot"]
    for s,S in zip(st["shots"],TL):
        a,b,n=S["t0"],S["t1"],S["n"]; sc=s["scene"]; fx=sc.get("fx",[]); calm="day" in fx
        if sc["set"] in("lane","front","forest") and n<fst: m+=cr*env(a,b,.2,.2)
        if s["purpose"] in("build","urgency","reaction","clue","obstacle","proof","race","cliffhanger") and not calm: m+=dr*.065*env(a,b,.8,.3)
        for ac in sc.get("actors",[]):
            if ac.get("do") in("walk","run","sneak","back_away"):
                p={"run":.36,"walk":.55,"sneak":.8,"back_away":.8}[ac["do"]]; t=a
                while t<b-.15: add(step(),t,.24 if ac["do"]=="run" else .15); t+=p
        if s["purpose"] in("urgency","reaction","build","clue","race") and not calm:
            t=a+.1; p=.62 if s["purpose"]=="race" else .85
            while t<b-.2:
                for q in(0,.23): u=E(.2); add(np.sin(2*np.pi*52*u)*np.exp(-u*20),t+q,.32)
                t+=p
        if "door_open" in fx: u=E(2.2); ph=np.cumsum(170+70*np.sin(2*np.pi*.6*u)+25*r.standard_normal(len(u)).cumsum()/np.sqrt(len(u)))/sr; z=f(((ph%1)<.12).astype(float),400,3000)*np.sin(np.pi*u/2.2)**.5; add(z/np.abs(z).max(),a+.3,.16)
        if "shake" in fx: hit(a+.05,.6)
        if "thunder" in fx: u=E(2.6); z=f(r.standard_normal(len(u)),35,420)*np.exp(-u*1.5)*(1+.7*np.sin(2*np.pi*3.1*u)); add(z/np.abs(z).max(),a+.55,.42)
        if "rain" in fx: z=f(r.standard_normal(N),1500,7000); m+=z/np.abs(z).max()*.10*env(a,b,.2,.2)
        if n in(fst,B["proof_action"]["shot"]) and "shake" not in fx: hit(a+(.1 if n==fst else .9),.45)
        if n in(fr,B["lesson"]["shot"]): u=E(2.4); add(sum(np.sin(2*np.pi*q*u*(1+.0008*k)) for k,q in enumerate((196,246.9,293.7,392)))*np.sin(np.pi*u/2.4)*.022,a+.3)
        js=S.get("scare")
        if js:
            m+=hi*.010*env(a,js,1.0,.05); m[(T>js-.5)&(T<js)]*=.05; u=E(min(2.1,END-js) if n==len(TL) else b-js); q=760+520*np.clip(u/.35,0,1)-260*np.clip((u-.5)/1,0,1)+38*np.sin(2*np.pi*27*u)+r.standard_normal(len(u)).cumsum()/np.sqrt(len(u))*60; p=np.cumsum(q)/sr
            sh=sum(((p*k%1)*2-1)*g for k,g in((1,.5),(1.503,.35),(2.01,.25)))+.5*r.standard_normal(len(u)); sh=f(sh,650,5200); add(sh/np.abs(sh).max()*np.clip(u/.03,0,1)*np.clip((u[-1]-u)/.25,0,1),js,.48,X); hit(js,.6)
    V=np.zeros(N); ty={n:c["type"] for n,c in st["cast"].items()}
    for S in TL:
        for c in S["clips"]:
            a,q=sf.read(os.path.join(wd,c["f"])); a=resample_poly(a,sr//q,1)
            if not (np.isfinite(a).all() and (np.abs(a)>.02).any()): raise SystemExit(f"shot {S['n']}: the voice clip is empty")
            a=a/np.sqrt(np.mean(a[np.abs(a)>.02]**2))*.155; i=int(c["t"]*sr)
            if ty.get(c["who"]) in("ghost_child","white_lady"):                      # a hollow echo for the dead
                a=np.concatenate([a,np.zeros(int(.7*sr))]); e=a.copy()
                for d,g in((.09,.42),(.17,.30),(.29,.20),(.43,.12)): k=int(d*sr); e[k:]+=g*a[:-k]
                a=e*.85
            n=min(len(a),N-i); V[i:i+n]+=a[:n]
    ev=sosfilt(butter(1,4,fs=sr,output="sos"),np.abs(V)); x=np.tanh((m*(1-.5*np.clip(ev*9,0,1))+V+X)*1.1)*np.clip((END-T)/.05,0,1); sf.write(os.path.join(wd,"mix.wav"),x/np.abs(x).max()*.72,sr); print("sound ok",round(END,1))
if __name__=="__main__": main(*sys.argv[1:3])
