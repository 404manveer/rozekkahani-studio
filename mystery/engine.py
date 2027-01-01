"""Story file -> frames. The story says WHAT happens (place, people, actions, mood, camera, scares); this file decides HOW it moves.
usage: engine.py still story.json timeline.json out.jpg t1 t2 ...   |   engine.py full story.json timeline.json mix.wav out.mp4"""
import sys, json, subprocess, os
from multiprocessing import Pool
import soundfile as sf
from sets import *
from dialogue_acting import speaker_at, turn_focus, gesture_weight
DO=dict(stand=0,walk=1,run=1,sneak=1,back_away=1,crouch=0,point=0,raise_lamp=0,pull_rope=0,wave=0,cover_face=0,reach=0,talk=0,fall=0,hug=0,glide=1,reveal=0,lunge=1)
MOOD=dict(calm=(.12,0,0),happy=(.15,1,0),worried=(.5,0,0),scared=(.9,0,.35),shocked=(1,0,.6),angry=(0,0,.2),sad=(.35,0,0),thinking=(.0,0,0))
FX=('window_lit','door_open','shadow','eyes','lamp_dying','dark','thunder','rain','fog','memory','day','shake')
VIEW=dict(wide=1.0,medium=1.5,close=2.25)
ST_={}; blink=lambda t,o=0:.05 if (t+o)%2.9<.11 else 1; D=lambda c,x,y:c.user_to_device(x,y)
def talk_level(S,t,name):
    for q in S['clips']:
        if q['who']==name and 0<=t-q['t']<q['d']: e=ST_['m'][q['f']]; return float(e[min(len(e)-1,int((t-q['t'])*30))])
    return 0
def wx(set_,x): w,gy,a,b,*_=SETS[set_]; return a+(b-a)*cl(float(x),-.1,1.1)
def move(a,S,sc,set_):
    "position, gait and facing of one actor at time u, with feet that do not slide"
    u,d=S['u'],S['d']; do=a.get('do','stand'); x0=wx(set_,a.get('x',.5)); x1=wx(set_,a['to']) if a.get('to') is not None and DO.get(do) else x0; g=RUN if do=='run' else WALK; dist=abs(x1-x0)
    dirn=1 if x1>=x0 else -1; face=dict(left=-1,right=1).get(a.get('face'),dirn if x1!=x0 else 1)
    if do=='back_away': face=-dirn
    if x1==x0: return x0,face,dict(STAND),False,0
    sp=lambda c:SPEED(g,c)*sc; lo,hi=(1.0,1.55) if g is RUN else ((.45,.75) if do in('sneak','back_away') else (.75,1.1)); cad=cl(dist/max(.5,d-.35)/sp(1),lo,hi); T=min(d,dist/sp(cad)); v=min(u,T); go=1-(ez(u,T-.12,T+.18) if T<d-.05 else 0)
    P=gait((v if do!='back_away' else -v)*cad+a.get('_o',0),g,go)
    if do=='back_away': P['lean']=-.12
    if do=='sneak': P['lean']+=.1
    return x0+dirn*min(dist,v*sp(cad)),face,P,(g is RUN and go>.5),go
FIRST=10.0                                                                                    # seconds that decide whether somebody stays
def over(t,a,b,k=.09): return ez(t,a,b)*(1+k*sin(pi*cl((t-b)/.35)))                           # a gesture goes a little too far and settles, like a real arm
def idle(P,t,o,lv=0):
    "nobody is a statue: breathing, weight shift, and the head moves with the own words"
    return dict(P,bob=P['bob']+2.6*sin(t*2.1+o*1.7),lean=P['lean']+.011*sin(t*.9+o*2.3),sway=P['sway']+.018*sin(t*1.3+o)+.07*lv*sin(t*9+o))
def cut_at(shot,S):
    "a long shot gets a second look at the same moment: after how many seconds? None = no cut. In the first ten seconds sooner than later"
    d=S['d']; C_=shot.get('camera',{}); sc=shot['scene']
    if sc.get('insert') or S.get('scare') is not None or C_.get('move')=='pan' or d<(4.6 if S['t0']>=FIRST else 3.4 if C_.get('move')=='snap' else 2.7) or not sc.get('actors'): return None
    gaps=[q['t']-S['t0']-.06 for q in S['clips'][1:]]; good=[g for g in gaps if .36*d<=g<=.68*d and 1.2<=g<=d-1.2]          # best between two spoken lines
    return min(good,key=lambda g:abs(g-d/2)) if good else (d*.5 if d>=2.6 else None)
def second_view(shot,S,pos,set_):
    "-> (view, who) or a fixed point for the second look: the strange thing first, then the face that speaks or feels most"
    sc=shot['scene']; view=shot.get('camera',{}).get('view','medium')
    if set_=='front' and 'window_lit' in sc.get('fx',[]) and view!='close': return (WX+45,WY+95,3.1)
    A=[a for a in sc['actors'] if a['name'] in pos]; talk=[q['who'] for q in S['clips'] if q['t']-S['t0']>=.4*S['d']]
    feel=lambda a:(a['name'] in talk,ST_['types'].get(a['name']) in('white_lady','ghost_child'),MOOD.get(a.get('mood','calm'),(0,))[0],bool(a.get('hold')))
    who=max(A,key=feel)['name']; near=[n for n in pos if n!=who and abs(pos[n][0]-pos[who][0])<600]
    return ('medium' if view=='close' or (view=='wide' and near) else 'close',who)
def view_far(pos,who): return any(abs(p[0]-pos[who][0])>=600 for p in pos.values())            # people far apart never fit into one closer view
def cam_of(shot,S,pos,set_):
    w,gy,a,b,*_=SETS[set_]; C_=shot.get('camera',{}); cut=cut_at(shot,S)
    if ST_.get('story',{}).get('manual_rehearsal'):
        cut=None   # keep the planned opening two-shot and stable speaker framing
    elif ST_.get('story',{}).get('dialogue_preview') and not shot['scene'].get('insert'):
        active=turn_focus(S['clips'],S.get('absolute_t',S['t0']+S['u']),pos)
        if active and len(pos)>1:
            # Stable medium shot, no dramatic push or shake.
            return cam_of(dict(shot,camera=dict(view='medium',on=[active],move='still'),
                               scene=dict(shot['scene'],insert={'prop':'dialogue-focus'})),S,pos,set_)

    if cut is not None and pos:
        if S['u']>=cut:
            v=second_view(shot,S,pos,set_); u2,d2=S['u']-cut,S['d']-cut
            if len(v)==3: x,y,z=v; return x,y,z*mix(1,1.14,u2/d2)
            shot=dict(shot,camera=dict(view=v[0],on=[v[1]] if v[0]=='close' or view_far(pos,v[1]) else list(pos),move='push')); S=dict(S,u=u2,d=d2)
        else: S=dict(S,d=cut)
        C_=shot['camera']
    view=C_.get('view','medium'); z=VIEW.get(view,1.5); u,d=S['u'],S['d']; on=C_.get('on'); on=on if isinstance(on,list) else [on] if on else list(pos)
    P=[pos[n] for n in on if n in pos] or [((a+b)/2,1.0)]; xs=[p[0] for p in P]; cx=sum(xs)/len(xs)
    if view!='wide' and max(p[1] for p in P)<.8: z*=1.22                                   # children are small: go closer
    if len(P)>1: z=min(z,cl(1080/(max(xs)-min(xs)+430),.0,3)); z=max(z,1.0)
    hd=max(p[1] for p in P); eye=gy-(430 if hd>.8 else 330)*max(.62,hd)
    cy=dict(wide=960,medium=gy-300*max(.8,hd),close=eye).get(view,960); mv=C_.get('move','push'); k=u/d
    if mv=='push': z*=mix(1,1.12,k)
    elif mv=='pull': z*=mix(1.12,1,k)
    elif mv=='pan' and C_.get('to') is not None:
        t=C_['to']; tx=pos[t][0] if t in pos else wx(set_,t) if isinstance(t,(int,float)) else cx; cx=mix(cx,tx,ez(k,.2,.8)); z=max(z,1.2)
    elif mv=='snap': q=ez(u,.1,.6); z=mix(1.0,max(z,1.7),q); cy=mix(960,gy-330,q)
    if set_=='front' and view=='wide': cy=960
    if cut is not None and view=='close':                                                          # no half face at the edge of a second look
        for n,(x,_) in pos.items():
            gap=abs(x-cx)
            if n not in on and gap<540/z+75: cx,z=(cx+x)/2,min(z,1080/(gap+300)); break           # they belong together: both faces, but closer
    return cx,cy,max(1.0,z,W/w*1.0001)
def draw(i):
    t=i/FPS; TL=ST_['tl']; Q=next((s for s in TL if t<s['t1']),TL[-1]); shot=ST_['story']['shots'][Q['n']-1]; S=dict(Q,u=t-Q['t0'],d=Q['t1']-Q['t0'],absolute_t=t); u,d=S['u'],S['d']; k=u/d
    if Q['n']==1: u=S['u']=min(d-.01,u+.45*(1-k)); k=u/d                                       # the film begins in the middle of a movement
    sc=shot['scene']; set_=sc['set']; w,gy,sa,sb,sky,amb=SETS[set_]; fx=sc.get('fx',[]); s,c=surf(W,H); rgb(c,(.02,.02,.05)); c.paint(); L=[]; eyes=[]; amb=list(amb); foga=.42 if 'fog' in fx else .24; fogy=1100 if 'fog' in fx else 1300; skyl=.38 if sky else 0
    warm=lambda p,R=400,g=1:L.append((p[0],p[1],R,g*(1+.05*sin(t*23)+.04*sin(t*37+1)),(.86,.50,.18))); cold=lambda p,R,g:L.append((p[0],p[1],R,g,(.14,.28,.46)))
    js=S.get('scare')                                                                       # the jump scare at the end of a part
    if js is not None and t>=js-.12:
        if t<js: return np.zeros((H,W,3),np.uint8)
        q=t-js; jw=ez(q,.12,.6); e=horror(c,540+7*sin(t*61),mix(820,760,jw),mix(1.5,2.35,ez(q,0,.75)),jw,t); L.append((540,1150,560,1.0,(.80,.74,.62))); amb=[.42,.34,.34]; foga=0; skyl=0; eyes=[(p,7,.8) for p in e]; fx=[]
        if Q['t1']-t<.22: rgb(c,(0,0,0),cl(1-(Q['t1']-t)/.22)); c.identity_matrix(); c.paint(); eyes=[]
    elif sc.get('insert'):                                                                   # object close-up
        K=sc['insert']; kind=K['prop']; cx,cy,z=wx(set_,.5),1000,1.45; cam(c,cx,cy,z,w); put(c,set_); c.identity_matrix(); rgb(c,(.02,.02,.05),.60); c.paint(); who=ST_['cast'].get(K.get('of')); sw=.04*sin(t*2.1); c.translate(540,860); z=7.2*mix(1,1.10,k)
        if kind in('footprints','diya','rope','bell'):
            if kind=='footprints': c.save(); c.scale(1,.62); c.arc(0,0,470,0,2*pi); c.restore(); rgb(c,(.70,.62,.54)); c.fill()
            c.scale(z,z); c.translate(0,-10); prop(c,kind,1,t,who); warm((540,860) if kind!='diya' else (770,560),400,1.0)
        else:
            c.scale(z,z); c.rotate(sw); fl=1
            if kind=='lantern':
                fl=mix(.95,.30,ez(k,.1,.85))*(1-.35*(sin(t*17)>.72)) if 'lamp_dying' in fx else 1; c.translate(0,-42); limb(c,[(-95,-14),(-8,-10)],40,(.36,.50,.58)); c.arc(0,-6,19,0,2*pi); fillink(c,SK0,4); p=lantern(c,0,fl)
                for q in range(-1,2): limb(c,[(q*9,-12),(q*9,8)],9,SK0,3)
                warm(p,430,.3+.85*fl)
            else:
                limb(c,[(70,130),(20,44)],30,SK0); prop(c,kind,1,t,who)
                for q in range(3): limb(c,[(34-q*11,46+q*5),(24-q*11,26+q*5)],10,SK0,3.4)
                warm((540,900),430,1.05)
        amb=[.48,.46,.60]; foga=0; skyl=0
    else:
        A=[]; pos={}
        for j,a in enumerate(sc.get('actors',[])):
            nm=a['name']; ty=ST_['types'].get(nm,'man'); base=1.0; g=ty=='white_lady'; st=None if g else ST_['cast'][nm]; sz=1.0 if g else st['sc']; a['_o']=j*.37; x,f,P,run,go=move(a,S,1.18 if g else sz,set_); y=gy+(0 if g else (j%3)*34); A.append((a,nm,g,st,x,y,f,P,run,go)); pos[nm]=(x,sz)
        cx,cy,z=cam_of(shot,S,pos,set_); shk=0
        if 'shake' in fx: shk=4*max(0,1-u/1.2)
        if set_=='lane':
            cam(c,cx,cy,z,w,shk,t); X=cl(cx,540/z,w-540/z); put(c,'morning' if 'day' in fx else 'sky',X-600); put(c,'far',300+(X-1500)*.7); put(c,'lane')
        else: cam(c,cx,cy,z,w,shk,t); put(c,set_)
        if set_=='front':
            lit=('window_lit' in fx)*(.85+.15*sin(t*13)); window(c,lit,t,mix(-50,45,ez(u,.5,1.6)) if lit else None)
            if lit: warm(D(c,WX+45,WY+90),110*z,.85); 
            if lit and u>1.8: eyes+=[(D(c,WX+45+q,WY+62),2*z,1) for q in (-8,8)]
        if set_=='court': op=ez(u,.3,2.3) if 'door_open' in fx else (1 if any(g for _,_,g,*_ in A) or shot.get('_open') else 0); inner(c,op*.8) if op>.02 else None; door(c,op); well(c,'back')
        j_={q[1]:n for n,q in enumerate(A)}
        behind=[q for q in A if set_=='court' and q[0].get('do')=='pull_rope']
        if set_=='court' and not any(q[0].get('in_well') for q in A): well(c,'front')
        for a,nm,g,st,x,y,f,P,run,go in sorted(A,key=lambda q:q[5]):
            do=a.get('do','stand'); br,sm,mo=MOOD.get(a.get('mood','calm'),MOOD['calm']); lv=talk_level(S,t,nm); mo=max(mo*.5,lv) if lv>.05 else (mo if br>.8 else 0); trem=1.7*sin(t*43+len(nm)) if br>.8 else 0; P=idle(P,t,j_[nm],lv) if not DO.get(do) or go<.05 else P; lamp=a.get('hold')=='lantern' or do=='raise_lamp'
            if g:                                                                            # the woman in white
                arm=.05; part=0; gx=x; gyy=y-120 if set_=='court' and x>1800 else y-60; s_=1.18; tw=7 if int(t*12)%7==0 else 0
                if do=='point': arm=ez(u,.3,1.4)
                if do=='reveal': part=ez(u,.35,1.5); warm(D(c,x-90,y-560),420,.1+.34*part); tw=0
                if do=='lunge': q=ez(u,d-.9,d-.1); s_=1.18*mix(1,2.1,q); gyy+=260*q
                if 'shadow' in fx: up=ez(u,.3,1.5); c.push_group(); ghost(c,gx+mix(80,430,up),gyy-40*up,mix(1.18,1.85,up),arm,t); pat=c.pop_group(); rgb(c,(.02,.01,.05),.15+.65*up); c.mask(pat)
                c.save()
                if f>0 and do!='reveal': c.translate(2*gx,0); c.scale(-1,1)
                ghost(c,gx+tw,gyy,s_,arm,t if part<.5 else 0,part,sin(t*5)*.6 if DO.get(do) else 0); c.restore(); cold(D(c,gx,gyy-560),300,.62 if part<.4 else .1); continue
            hold=a.get('hold'); hold=None if hold in(None,'lantern') else hold; kw=dict(eye=blink(t,len(nm)),brow=br,mouth=mo,smile=sm if lv<.05 else 0,t=t,run=run,hold=hold); lan=None
            if lamp: fl=mix(.8,.22,k)*(1-.5*(sin(t*19)>.4)) if 'lamp_dying' in fx else 1; lan=fl; kw['armN']=(.85+.1*P['sw'],.95)
            if do=='crouch': q=ez(u,0,.6); P=dict(STAND,lean=.85*q,bob=88*q); kw.update(armF=(mix(.1,.35,q),.2),ly=1.1*q)
            elif do=='point': q=over(u,.15,.55); kw['armF' if lamp else 'armN']=(1.5*q,.05)
            elif do=='raise_lamp': q=over(u,.2,.95,.05); kw['armN']=(mix(1.1,2.45,q),mix(.9,.35,q))
            elif do=='pull_rope': pu=sin(u*7.5); P=dict(STAND,lean=-.18-.07*pu,near=(52,0,0),far=(-58,0,0),bob=16); kw.update(armN=(1.35+.22*pu,.35),armF=(1.35-.22*pu,.45)); lan=None
            elif do=='wave': q=.35*sin(t*12); kw.update(armN=(1.95+q,.6),armF=(-2.05+q,-.55)); lan=None
            elif do=='cover_face': kw.update(armN=(1.15,1.75),armF=(.95,1.85),tilt=.18); lan=None
            elif do=='reach': q=over(u,.2,.8); kw['armF' if lamp else 'armN']=(1.25*q,.15); P=dict(P,lean=.12*q)
            elif do=='hug': kw.update(armN=(1.05,.75),armF=(1.15,.6)); P=dict(P,lean=.1); lan=None
            elif do=='talk':
                if ST_['story'].get('dialogue_preview'):
                    speaking=speaker_at(S['clips'],t)==nm
                    weight=gesture_weight(lv,speaking)
                    q=.15*sin(t*5+len(nm))*weight
                    if speaking: kw['armF' if lamp else 'armN']=(.45+.3*weight+q,.8+.35*weight+q)
                    else: kw.update(tilt=.035*sin(t*1.8+len(nm)))
                else:
                    q=.22*sin(t*5+len(nm)); kw['armF' if lamp else 'armN']=(.75+q,1.15+q)
            elif hold in('stick','diya','letter','photo','book','doll') and not lamp: kw['armN']=(.7,.95)
            elif br>.8 and not DO.get(do) and not lamp: kw.update(armN=(.75,1.7),armF=(.55,1.8))
            if a.get('mood')=='thinking': kw.update(eye=.62*kw['eye'],look=.5)
            if a.get('mood')=='sad': kw.update(tilt=.16,ly=.8)
            if a.get('look_back'): kw['turn']=ez(u,.3,.8)
            c.save()
            if do=='fall': q=ez(u,.2,.8); c.translate(x,y-20*q); c.rotate(-1.45*q*f); c.translate(-x,-y)
            elif a.get('in_well') and set_=='court': yy=mix(1890,1560,ez(u,.3,min(2.4,d-.4))); c.rectangle(0,0,w,1498); c.clip(); x,y=556,yy; kw.update(armN=(2.0,1.0),armF=(-2.0,-1.0))
            else: shadow(c,x,y,st['sc'],-50*f)
            o=person(c,st,x+trem,y,1.0,f,P,lan=lan,**kw); c.restore()
            if lan is not None: warm(o['lamp'],400 if z<2 else 470,.35+.7*lan)
            if ST_['types'].get(nm)=='ghost_child': cold(D(c,x,y-300),230,.75)
            if hold=='diya': warm(o['far'],260,.8)
            if a.get('in_well') and set_=='court': well(c,'front')
        for q in behind: c.set_line_width(7); rgb(c,(.70,.58,.40)); c.move_to(560,1130); c.line_to(q[4]-90,1340+18*sin(u*7.5)); c.stroke()
        if 'eyes' in fx:
            q=ez(u,.35*d,.35*d+.4); ex=cl(cx+(300/z)*(1 if sum(p[0] for p in pos.values())/max(1,len(pos))<=cx+1 else -1),60,w-60); 
            if set_=='court' and abs(cx-2100)<480/z: ex=2100
            eyes+=[(D(c,ex+m,980 if set_!='forest' else 1080),3.2*z,q*(.0 if blink(t,1)<.5 else 1)) for m in (-22,22)]
        if sc.get('thought') in ST_['cast']:
            m=ez(u,.15,.6)*(1-ez(u,d-.45,d-.1)); c.identity_matrix(); c.push_group(); c.arc(330,430,250,0,2*pi); c.clip(); rgb(c,(.95,.72,.42)); c.paint(); T_=ST_['cast'][sc['thought']]; kk=1.35 if T_['sc']>.8 else 1.9; person(c,T_,300,430+(720 if T_['sc']>.8 else 560),kk,1,STAND,eye=blink(t,1),brow=.25,mouth=.3+.3*sin(t*13),armN=(1.7,.9),t=t); c.identity_matrix(); c.reset_clip(); c.arc(330,430,250,0,2*pi); c.set_line_width(12); rgb(c,(.98,.90,.70)); c.stroke(); c.pop_group_to_source(); c.paint_with_alpha(m); L.append((330,430,190,m,(.6,.6,.45)))
        if not any(q[3]>.6 for q in L) and not any(q[2] for q in A): amb=[v*1.38 for v in amb]                 # nobody carries a light: moonlight must be enough to see
        if 'dark' in fx: amb=[v*(.72 if t>FIRST else .95) for v in amb]; skyl*=.6                  # in the first seconds people must SEE what is strange, also in daylight on a small phone
        if 'day' in fx: amb=[1.04,.98,.90]; skyl=0; foga=.05
    th=0
    if 'thunder' in fx: th=max(0,1-abs(u-.5)/.10)+.7*max(0,1-abs(u-.75)/.16); amb=[v+.75*th for v in amb]
    im=np.frombuffer(s.get_data(),np.uint8).reshape(H,W,4)[...,:3]; yy,xx=np.mgrid[0:240,0:135].astype(np.float32)*8; M=np.zeros((240,135,3),np.float32)+np.array(amb[::-1],np.float32)
    if skyl: M+=(np.clip((1150-yy)/700,0,1)*skyl)[...,None]
    halo=np.zeros((240,135,3),np.float32); tot=max(1,sum(q[3] for q in L)/1.9)
    for x,y,R,g,col in L:
        d2=(xx-x)**2+((yy-y)*1.05)**2; M+=(np.exp(-d2/(2*R*R))*g/tot)[...,None]*np.array(col[::-1],np.float32)
        if col[0]>.8 and col[2]<.3: halo+=(np.exp(-d2/(2*(R*.24)**2))*.36*g/tot)[...,None]*np.array([40,120,205],np.float32)
    M*=(1-.46*np.clip(np.hypot((xx-540)/760,(yy-960)/1250)-.45,0,1))[...,None]; im=cv2.multiply(im,cv2.resize(np.clip(M*110,0,255).astype(np.uint8),(W,H)),scale=1/110)
    if foga: x0=int(t*26)%600; fh=240-fogy//8; band=cv2.resize(SP['fog'][:,x0:x0+330],(135,fh)); halo[fogy//8:]+=(band*np.sin(np.linspace(0,pi,fh))[:,None]*foga)[...,None]*np.array([128,104,88],np.float32)
    if eyes:
        e=np.zeros((960,540),np.float32); [cv2.circle(e,(int(p[0]/2),int(p[1]/2)),max(1,int(r/2+.5)),float(a),-1,cv2.LINE_AA) for p,r,a in eyes if -999<p[0]<2999]; r=eyes[0][1]; e=e+cv2.GaussianBlur(e,(0,0),1.5+r*1.1)*2.6; im=cv2.add(im,cv2.resize(np.clip(e[...,None]*np.array([110,205,255]),0,255).astype(np.uint8),(W,H)))
    im=cv2.add(im,cv2.resize(np.clip(halo,0,255).astype(np.uint8),(W,H)))
    if 'rain' in fx:
        r=np.random.default_rng(i//1); v=np.zeros((960,540),np.uint8)
        for _ in range(150): x,y=int(r.integers(0,560)),int(r.integers(-40,960)); cv2.line(v,(x,y),(x-7,y+38),int(r.integers(40,110)),1,cv2.LINE_AA)
        im=cv2.add(im,cv2.cvtColor(cv2.resize(v,(W,H)),cv2.COLOR_GRAY2BGR))
    if 'memory' in fx: g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY); im=cv2.addWeighted(im,.35,cv2.merge([cv2.convertScaleAbs(g,alpha=.66),cv2.convertScaleAbs(g,alpha=.94),cv2.convertScaleAbs(g,alpha=1.2)]),.65,10)
    # no fade from black: the first frame is the picture that people see while they scroll
    if ST_['lab'] is not None and FIRST+.4<t<FIRST+3.1:                                         # "PART 2/4" comes after the story has begun, and never on a complete story
        q=t-FIRST-.4; im=im.copy(); a=ez(q,0,.3)*(1-ez(q,2.3,2.7)); Z=ST_['lab']; y0,x0=150,W//2-Z.shape[1]//2; q=im[y0:y0+Z.shape[0],x0:x0+Z.shape[1]]; al=Z[...,3:]/255*a; q[:]=(q*(1-al)+Z[...,:3]*a).clip(0,255).astype(np.uint8)
    return cv2.cvtColor(im,cv2.COLOR_BGR2RGB)
def label(p,of):
    from PIL import Image,ImageDraw,ImageFont
    im=Image.new("RGBA",(300,92),(0,0,0,0)); dr=ImageDraw.Draw(im); dr.rounded_rectangle((3,3,296,88),22,fill=(12,12,22,235),outline=(240,196,84,255),width=5)
    ft=next((x for x in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf","/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf") if os.path.exists(x)),None); f=ImageFont.truetype(ft,44) if ft else ImageFont.load_default(44)
    dr.text((150,45),f"PART {p}/{of}",font=f,fill=(255,244,214,255),anchor="mm"); a=np.array(im); return np.dstack([a[...,2]*(a[...,3]/255),a[...,1]*(a[...,3]/255),a[...,0]*(a[...,3]/255),a[...,3]])
def setup(story,tl):
    st=json.load(open(story,encoding='utf-8')); TL=json.load(open(tl)); init(); ST_.update(story=st,tl=TL,types={n:c['type'] for n,c in st['cast'].items()},cast={n:style(c) for n,c in st['cast'].items() if c['type']!='white_lady'},m={},lab=label(st['series']['part'],st['series']['of']) if st['series'].get('of',1)>1 else None)
    op=False
    for s in st['shots']:
        if s['scene']['set']=='court': s['_open']=op; op=op or 'door_open' in s['scene'].get('fx',[])
    base=os.path.dirname(os.path.abspath(tl))
    for s in TL:
        for q in s['clips']: a,r=sf.read(os.path.join(base,q['f'])); h=r//30; e=np.array([np.sqrt(np.mean(a[i*h:(i+1)*h]**2)) for i in range(max(1,len(a)//h))]); ST_['m'][q['f']]=e/max(1e-6,e.max())
if __name__=="__main__":
    setup(sys.argv[2],sys.argv[3]); END=ST_['tl'][-1]['t1']
    if sys.argv[1]=="still":
        T=[float(a) for a in sys.argv[5:]] or [s['t0']+.62*(s['t1']-s['t0']) for s in ST_['tl']]+[END-.5]
        with Pool(2) as p: ims=[cv2.resize(f,(300,533),interpolation=cv2.INTER_AREA) for f in p.imap(draw,[int(x*FPS) for x in T])]
        while len(ims)%7: ims.append(ims[0]*0)
        cv2.imwrite(sys.argv[4],cv2.cvtColor(np.vstack([np.hstack(ims[j:j+7]) for j in range(0,len(ims),7)]),cv2.COLOR_RGB2BGR))
    else:
        ff=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-i",sys.argv[4],"-c:v","libx264","-crf","19","-preset","veryfast","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-ar","48000","-movflags","+faststart",sys.argv[5]],stdin=subprocess.PIPE)
        with Pool(os.cpu_count() or 2) as p:
            for f in p.imap(draw,range(int(END*FPS)),chunksize=4): ff.stdin.write(f.tobytes())
        ff.stdin.close(); sys.exit(ff.wait())

