import numpy as np, soundfile as sf, json
from scipy.signal import butter,sosfilt,resample_poly
sr=48000; TL=json.load(open('timeline.json')); END=TL[-1]['t1']; N=int(END*sr); T=np.arange(N)/sr; r=np.random.default_rng(1); m=np.zeros(N); X=np.zeros(N); S={s['n']:s for s in TL}; at=lambda n,d=0:S[n]['t0']+d
f=lambda x,lo,hi:sosfilt(butter(2,[lo,hi],'band',fs=sr,output='sos'),x)
def add(x,t,g=1,B=None):
    B=m if B is None else B; i=int(t*sr); n=min(len(x),N-i)
    if n>0: B[i:i+n]+=g*x[:n]
env=lambda t0,t1,a=.6,b=.6:np.clip((T-t0)/a,0,1)*np.clip((t1-T)/b,0,1); E=lambda d:np.arange(int(d*sr))/sr
w=f(r.standard_normal(N),180,700); m+=.17*w/np.abs(w).max()*(1+.6*np.sin(2*np.pi*.17*T))
m+=f(np.sin(2*np.pi*4300*T)*(np.sin(2*np.pi*31*T)>0)*(np.sin(2*np.pi*1.3*T)>.2),3500,5200)*.012*(T<at(5))                 # crickets go quiet when the door opens
dr=np.sin(2*np.pi*55*T)+.7*np.sin(2*np.pi*58.3*T)+.4*np.sin(2*np.pi*82.5*T); m+=dr*.06*(env(at(4),at(11),4,.5)+.8*env(at(12),at(15),1,1)+1.2*env(at(19),END,1.5,.1))
hi=np.sin(2*np.pi*(1180+8*np.sin(2*np.pi*5*T))*T)+np.sin(2*np.pi*1251*T); m+=hi*.010*(env(at(6),at(8,2),.05,1.5)+env(at(19,1.5),END-1.6,1.5,.05))
def step(): u=E(.16); e=np.exp(-u*38); return (np.sin(2*np.pi*78*u)*.6+f(r.standard_normal(len(u)),300,2200)*.5)*e
def steps(t0,t1,cad,g): 
    t=t0
    while t<t1: add(step(),t,g); t+=.5/cad
steps(at(1),at(1,1.6),.95,.2); steps(at(3),at(3,1.6),1.45,.16); steps(at(3,.1),at(3,1.6),1.6,.13); steps(at(3,1.6),at(4)-.1,.9,.2); steps(at(13),at(13,1.4),1.25,.26); steps(at(17,1.7),at(17,2.9),1.6,.14); steps(at(17,1.8),at(17,2.9),1.7,.12); steps(at(18),at(19)-.1,.8,.13)
u=E(2.3); ph=np.cumsum(170+70*np.sin(2*np.pi*.6*u)+25*r.standard_normal(len(u)).cumsum()/np.sqrt(len(u)))/sr; cz=f(((ph%1)<.12).astype(float),400,3000)*np.sin(np.pi*u/2.3)**.5; add(cz/np.abs(cz).max(),at(5,.45),.16)
def beat(t0,t1,p,g):
    t=t0
    while t<t1:
        for d in (0,.23): u=E(.2); add(np.sin(2*np.pi*52*u)*np.exp(-u*20),t+d,g)
        t+=p
beat(at(4,.2),at(5),.95,.34); beat(at(7),at(10,1),.78,.36); beat(at(12,1),at(14),.62,.34)
def hit(t,g): u=E(1.8); add((np.sin(2*np.pi*(46+30*np.exp(-u*9))*u)*np.exp(-u*2.2)+.25*f(r.standard_normal(len(u)),200,1500)*np.exp(-u*3)),t,g)
hit(at(6,.12),.55); hit(at(10,1.55),.35); hit(at(19,2.3),.28)
u=E(2.2); pad=sum(np.sin(2*np.pi*q*u*(1+.0008*k)) for k,q in enumerate((196,246.9,293.7,392)))*np.sin(np.pi*u/2.2)*.022; add(pad,at(16,.7)); add(pad,at(18,.4))   # warm chord on the kind reveal
# the last scare: silence, then a shriek
L=S[19]['clips'][0]; js=L['t']+L['d']+.75; q=(T>js-.55)&(T<js); m[q]*=.05; u=E(END-js); fr=760+520*np.clip(u/.35,0,1)-260*np.clip((u-.5)/1,0,1)+38*np.sin(2*np.pi*27*u)+r.standard_normal(len(u)).cumsum()/np.sqrt(len(u))*60; p=np.cumsum(fr)/sr
sh=sum(((p*k%1)*2-1)*g for k,g in ((1,.5),(1.503,.35),(2.01,.25)))+.5*r.standard_normal(len(u)); sh=f(sh,650,5200); sh=sh/np.abs(sh).max()*np.clip(u/.03,0,1)*np.clip((u[-1]-u)/.25,0,1); add(sh,js,.50,X); hit(js,.6)
V=np.zeros(N)
for s in TL:
    for c in s['clips']: a,_=sf.read(c['f']); a=resample_poly(a,2,1); a=a/np.sqrt(np.mean(a[np.abs(a)>.02]**2))*.155; i=int(c['t']*sr); V[i:i+len(a)]+=a[:N-i]
ev=sosfilt(butter(1,4,fs=sr,output='sos'),np.abs(V)); x=np.tanh((m*(1-.5*np.clip(ev*9,0,1))+V+X)*1.1); x*=np.clip((END-T)/.05,0,1); sf.write('mix.wav',x/np.abs(x).max()*.72,sr); print('scare at',round(js,2),'end',END)
