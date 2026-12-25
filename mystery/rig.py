"""Jointed cast. One body, many people: a style dictionary changes clothes, hair and size."""
from base import *
def foot(u,ST,DU,LI):
    u%=1
    if u<DU: return ST*(.5-u/DU),0,(-.28*max(0,1-u/.1)+.5*max(0,(u-DU+.15)/.15))
    v=(u-DU)/(1-DU); e=v*v*(3-2*v); return ST*(e-.5),-LI*sin(pi*v),.5*(1-v)-.28*v
STAND=dict(near=(22,0,0),far=(-26,0,0),bob=0,lean=0,sway=0,hem=0,sw=0)
WALK=(170,.6,52); RUN=(270,.42,105); SPEED=lambda g,cad:g[0]/g[1]*cad       # ground speed that keeps the feet planted
def gait(p,g=WALK,amt=1):
    n,f=foot(p,*g),foot(p+.5,*g); s=sin(2*pi*p+pi/2); r=g is RUN
    return dict(near=tuple(mix(a,b,amt) for a,b in zip((22,0,0),n)),far=tuple(mix(a,b,amt) for a,b in zip((-26,0,0),f)),bob=((-16 if r else -9)*cos(4*pi*(p-.05))+(22 if r else 4))*amt,lean=(.24 if r else .07)*amt,sway=.05*sin(2*pi*p)*amt,hem=s*amt,sw=s*amt)
def swing(P,run=False,k=1): s=P['sw']*k; return ((1.05*s,1.45) if run else (.62*s-.05,.35+.25*max(0,s)))
SK,SKF=SK0,SKF0=(.80,.56,.38),(.62,.42,.29); BLK=(.12,.09,.10)
ST=dict(
 raghu=dict(top=(.30,.44,.52),topd=(.22,.33,.42),arm=(.36,.50,.58),leg=(.86,.80,.68),legd=(.66,.60,.52),hair='short',moust=1,muff=(.66,.18,.16),sc=1),
 old=dict(top=(.62,.46,.28),topd=(.48,.35,.21),arm=(.68,.51,.32),leg=(.90,.88,.82),legd=(.70,.68,.62),hair='turban',cloth=(.86,.62,.22),beard=(.88,.87,.85),sc=.97),
 man=dict(top=(.36,.50,.30),topd=(.27,.39,.23),arm=(.42,.57,.35),leg=(.50,.42,.38),legd=(.39,.33,.30),hair='short',sc=1.02),
 bai=dict(top=(.62,.24,.42),topd=(.48,.17,.32),arm=(.92,.70,.30),skirt=1,hair='bun',cloth=(.92,.70,.30),bindi=1,sc=.93),
 girl=dict(top=(.93,.50,.55),topd=(.76,.37,.43),arm=(.95,.60,.62),leg=SK,legd=SKF,hair='tails',frock=1,sc=.62,head=1.28),
 kaki=dict(top=(.80,.81,.84),topd=(.62,.64,.70),arm=(.72,.74,.79),skirt=1,hair='pallu',cloth=(.84,.85,.88),grey=1,wrinkle=1,sc=.95),
 dadi=dict(top=(.52,.30,.50),topd=(.40,.22,.39),arm=(.60,.38,.57),skirt=1,hair='pallu',cloth=(.70,.46,.64),grey=1,wrinkle=1,bindi=1,sc=.95))
ST.update(boy=dict(top=(.92,.62,.24),topd=(.74,.48,.17),arm=(.95,.70,.36),leg=(.34,.40,.56),legd=(.26,.31,.44),hair='short',sc=.66,head=1.25),
 gchild=dict(top=(.60,.66,.74),topd=(.42,.48,.58),arm=(.56,.62,.70),leg=(.58,.64,.68),legd=(.44,.49,.55),hair='tails',frock=1,sc=.62,head=1.28,skin=(.62,.69,.72),skinf=(.46,.53,.57)))
TYPES=dict(man='man',woman='bai',old_man='old',old_woman='dadi',girl='girl',boy='boy',ghost_child='gchild')
PAL=dict(red=(.70,.20,.20),blue=(.28,.42,.62),green=(.34,.50,.30),yellow=(.88,.68,.26),purple=(.52,.32,.56),brown=(.60,.44,.28),white=(.80,.81,.84),pink=(.92,.50,.56),orange=(.88,.52,.24),grey=(.50,.52,.56),teal=(.26,.48,.50))
def style(spec):
    "cast entry from the story file -> drawing style"
    if spec.get('like') in ST: return ST[spec['like']]
    st=dict(ST[TYPES[spec['type']]]); k=PAL.get(spec.get('color'))
    if k and spec['type']!='ghost_child': st.update(top=k,topd=tuple(v*.78 for v in k),arm=k if not st.get('skirt') else st['arm'])
    if spec.get('moustache'): st['moust']=1
    if spec.get('turban'): st.update(hair='turban',cloth=PAL.get(spec.get('turban'),(.86,.62,.22)))
    return st
def shoe(c,a,r,col):
    c.save(); c.translate(*a); c.rotate(r); c.move_to(-22,-14); c.line_to(16,-16); c.curve_to(40,-10,62,-2,66,-16); c.curve_to(72,8,60,20,40,20); c.line_to(-20,20); c.curve_to(-32,18,-30,-6,-22,-14); c.close_path(); fillink(c,col,5); c.restore()
def lantern(c,sw=0,fl=1):
    c.save(); c.rotate(sw); m=(.35,.30,.28); rgb(c,INK); c.set_line_width(5); c.arc(0,26,22,pi,2*pi); c.stroke(); c.rectangle(-20,26,40,10); fillink(c,m,4)
    c.move_to(-16,36); c.curve_to(-30,54,-28,76,-18,88); c.line_to(18,88); c.curve_to(28,76,30,54,16,36); c.close_path(); g=mix(.18,1,fl); fillink(c,(1*g,.80*g,.36*g+.05),4)
    if fl>.03: c.save(); c.translate(0,86-18*mix(.3,1,fl)); c.scale(.6*mix(.5,1,fl),1.3*mix(.3,1,fl)); c.arc(0,0,11,0,2*pi); c.restore(); rgb(c,(1,1,.88)); c.fill()
    c.rectangle(-22,88,44,13); fillink(c,m,4); p=c.user_to_device(0,64); c.restore(); return p
def slipper(c,x,y,s,r=0):
    c.save(); c.translate(x,y); c.scale(s,s); c.rotate(r); c.save(); c.scale(1,.45); c.arc(0,0,34,0,2*pi); c.restore(); fillink(c,(.95,.45,.52),4); c.set_line_width(8); rgb(c,(.98,.85,.35)); c.move_to(-4,-14); c.curve_to(6,-24,18,-16,20,-2); c.stroke(); c.restore()
def hair_back(c,st,f):
    k=(.62,.62,.65) if st.get('grey') else BLK
    if st['hair']=='bun': c.arc(-62*f,-2,30,0,2*pi); fillink(c,k,4)
    if st['hair']=='tails':
        for q in (-62,58): c.save(); c.translate(q,8); c.rotate(.35 if q<0 else -.35); c.scale(.62,1.25); c.arc(0,20,30,0,2*pi); c.restore(); fillink(c,k,4); c.arc(q*.95,-14,10,0,2*pi); fillink(c,(.98,.80,.25),3)
    if st['hair']=='pallu': c.move_to(-20,-92); c.curve_to(-108,-86,-92,40,-84,112); c.line_to(60,104); c.curve_to(82,20,86,-84,-20,-92); c.close_path(); fillink(c,st['cloth'],5)
def hair_front(c,st,f):
    h=st['hair']; k=(.70,.70,.72) if st.get('grey') else BLK
    c.move_to(-62,8); c.curve_to(-78,-60,-40,-96,8,-88); c.curve_to(50,-92,76,-50,60,-8); c.curve_to(48,-34,40-14*(1-f),-40,18*f,-34); c.curve_to(-10,-28,-34,-36,-44,-8); c.curve_to(-50,6,-56,12,-62,8); c.close_path(); fillink(c,k,4)
    if h=='turban':
        c.move_to(-70,-22); c.curve_to(-88,-92,-20,-122,24,-104); c.curve_to(84,-100,80,-44,64,-24); c.curve_to(20,-44,-30,-42,-70,-22); c.close_path(); fillink(c,st['cloth'],5); rgb(c,INK,.5); c.set_line_width(4)
        for q in (0,18,36): c.move_to(-66,-34-q); c.curve_to(-20,-62-q,24,-60-q*.7,60,-40-q); c.stroke()
    if h=='pallu': c.move_to(-66,30); c.curve_to(-92,-70,-40,-112,10,-100); c.curve_to(66,-100,84,-40,66,20); c.curve_to(62,-40,40,-70,4,-70); c.curve_to(-36,-70,-52,-30,-50,30); c.close_path(); fillink(c,st['cloth'],5)
def face(c,st,f,look,eye,brow,mouth,smile=0,ly=0):
    fx=lambda v:v*f
    for ex in (2,38):
        X=fx(ex)+look*3; R=15*mix(.74,1.12,brow); o=max(.06,eye*mix(.8,1,brow)); c.save(); c.translate(X,4); c.scale(1,1.2*o); c.arc(0,0,R,0,2*pi); c.restore(); rgb(c,(.97,.96,.92)); c.fill_preserve(); rgb(c,INK); c.set_line_width(4); c.stroke()
        if o>.3: c.arc(X+5*f+look*5,5+ly*6,mix(7.5,5,brow),0,2*pi); rgb(c,INK); c.fill(); c.arc(X+7*f+look*5,2+ly*6,2.2,0,2*pi); rgb(c,(1,1,1)); c.fill()
        c.set_line_width(7 if not st.get('skirt') else 4.5); rgb(c,(.55,.55,.57) if st.get('grey') else INK); c.set_line_cap(C.LINE_CAP_ROUND); up=-24-14*brow; q=(ex==2)==(f>0); c.move_to(X-14,up+(6 if q else -2)*brow); c.line_to(X+14,up+(-2 if q else 6)*brow); c.stroke()
    c.set_line_width(5); rgb(c,(.5,.32,.22)); c.move_to(fx(24),8); c.curve_to(fx(36),20,fx(36),26,fx(22),26); c.stroke()
    if st.get('beard'): c.move_to(fx(-34),30); c.curve_to(fx(-20),96,fx(48),100,fx(56),28); c.curve_to(fx(40),36,fx(-8),30,fx(-34),30); c.close_path(); fillink(c,st['beard'],4)
    if smile and mouth<.1: c.set_line_width(6); rgb(c,(.45,.14,.13)); c.move_to(fx(2),42); c.curve_to(fx(12),42+14*smile,fx(30),42+14*smile,fx(40),40); c.stroke()
    else: c.save(); c.translate(fx(20),46); c.scale(1,.35+1.5*mouth); c.arc(0,0,9+5*mouth,0,2*pi); c.restore(); rgb(c,(.36,.09,.10)); c.fill()
    if st.get('moust'): c.set_line_width(10); rgb(c,BLK); c.move_to(fx(-2),40); c.curve_to(fx(10),31,fx(14),33,fx(20),36); c.curve_to(fx(26),33,fx(34),31,fx(44),40); c.stroke()
    if st.get('bindi'): c.arc(fx(20),-22,5,0,2*pi); rgb(c,(.8,.1,.12)); c.fill()
    if st.get('wrinkle'):
        c.set_line_width(3); rgb(c,(.5,.33,.24),.8)
        for q in ((-22,18,-26,28),(56,16,60,26),(-8,32,-12,46),(50,32,53,46)): c.move_to(fx(q[0]),q[1]); c.line_to(fx(q[2]),q[3]); c.stroke()
def prop(c,kind,s=1,t=0,who=None):
    "small story objects, drawn around their centre (about 80 units wide)"
    c.save(); c.scale(s,s); brass,wood,paper=(.80,.62,.26),(.46,.30,.20),(.90,.83,.66); c.set_line_cap(C.LINE_CAP_ROUND)
    if kind=='slipper': slipper(c,0,0,1.1)
    elif kind=='key': c.arc(-26,0,17,0,2*pi); c.arc_negative(-26,0,8,2*pi,0); fillink(c,brass,4); c.rectangle(-10,-5,52,10); fillink(c,brass,4); c.rectangle(24,4,8,15); fillink(c,brass,4); c.rectangle(36,4,7,12); fillink(c,brass,4)
    elif kind=='lock': c.set_line_width(10); rgb(c,INK); c.arc(0,-14,19,pi,2*pi); c.stroke(); c.rectangle(-30,-14,60,48); fillink(c,(.52,.42,.30),5); c.arc(0,6,7,0,2*pi); rgb(c,INK); c.fill(); c.rectangle(-3,6,6,16); c.fill()
    elif kind=='ring': c.set_line_width(13); rgb(c,INK); c.arc(0,6,21,0,2*pi); c.stroke(); c.set_line_width(7); rgb(c,(.95,.77,.30)); c.arc(0,6,21,0,2*pi); c.stroke(); c.move_to(-12,-20); c.line_to(0,-34); c.line_to(12,-20); c.line_to(0,-8); c.close_path(); fillink(c,(.80,.12,.18),4)
    elif kind in('letter','book'):
        if kind=='book': c.rectangle(-38,-30,76,62); fillink(c,(.42,.18,.16),5)
        c.save(); c.rotate(-.05); c.rectangle(-33,-27,66,54); fillink(c,paper,3); rgb(c,(.35,.26,.22)); c.set_line_width(2.4)
        for q in range(6): c.move_to(-26,-18+q*8); [c.line_to(-26+i*4,-18+q*8+2*sin(i*2.1+q)) for i in range(1,(13 if q<5 else 7))]; c.stroke()
        c.restore()
    elif kind=='photo':
        c.save(); c.rotate(.04); c.rectangle(-36,-44,72,88); fillink(c,wood,5); c.rectangle(-28,-36,56,72); c.clip(); rgb(c,(.83,.72,.52)); c.paint(); c.translate(0,112); person(c,who or ST['girl'],-6,0,.36 if (who or {}).get('sc',.6)<.8 else .27,1,STAND,smile=.6); rgb(c,(.60,.42,.20),.35); c.paint(); c.restore()
    elif kind=='diya': c.move_to(-34,0); c.curve_to(-26,30,26,30,36,-2); c.curve_to(14,8,-14,8,-34,0); c.close_path(); fillink(c,(.68,.36,.20),5); f=1+.12*sin(t*19); c.move_to(26,-2); c.curve_to(12,-22,24,-32,28,-50*f); c.curve_to(42,-30,44,-14,26,-2); c.close_path(); rgb(c,(1,.72,.22)); c.fill()
    elif kind=='bell': c.move_to(-28,22); c.curve_to(-18,8,-20,-34,0,-36); c.curve_to(20,-34,18,8,28,22); c.close_path(); fillink(c,brass,5); c.arc(0,28,7,0,2*pi); fillink(c,(.5,.36,.16),4)
    elif kind=='doll': person(c,ST['girl'],0,42,.28,1,STAND,eye=1,smile=.4,armN=(1.2,.1),armF=(-1.2,-.1))
    elif kind=='clock':
        c.arc(0,0,40,0,2*pi); fillink(c,(.36,.24,.17),6); c.arc(0,0,32,0,2*pi); fillink(c,(.93,.88,.74),3)
        for q in range(12): c.move_to(27*sin(q*pi/6),-27*cos(q*pi/6)); c.line_to(31*sin(q*pi/6),-31*cos(q*pi/6)); c.set_line_width(3); rgb(c,INK); c.stroke()
        for l,a,w in ((15,-.06,5),(25,-.42+.07*int(t),3)): c.move_to(0,0); c.line_to(l*sin(a),-l*cos(a)); c.set_line_width(w); c.stroke()
    elif kind=='footprints':
        for q in range(3):
            for m in (-1,1): c.save(); c.translate(-30+q*28+m*4,m*13-q*3); c.rotate(1.45); c.save(); c.scale(.55,1); c.arc(0,0,11,0,2*pi); c.restore(); rgb(c,(.08,.07,.10),.85); c.fill(); [ (c.arc(-5+k*2.6,-14,1.7,0,2*pi),c.fill()) for k in range(5)]; c.restore()
    elif kind=='stick': limb(c,[(0,-60),(4,70)],9,wood,4)
    elif kind=='rope': c.set_line_width(8); rgb(c,(.70,.58,.40)); [ (c.new_path(),c.arc(0,q*6,24,0,2*pi),c.stroke()) for q in range(3)]
    c.restore()
PROPS=('lantern','slipper','key','lock','ring','letter','book','photo','diya','bell','doll','clock','footprints','stick','rope')
def person(c,who,x,y,s,fc,P,look=0,eye=1,brow=0,mouth=0,armN=None,armF=None,turn=0,t=0,lan=None,run=False,tilt=0,smile=0,ly=0,hold=None):
    st=ST[who] if isinstance(who,str) else who; SK,SKF=st.get('skin',SK0),st.get('skinf',SKF0); s*=st['sc']; c.save(); c.translate(x,y); c.scale(s*fc,s); out={}
    hip=(0,-262+P['bob']); L=P['lean']; sh=(hip[0]+sin(L)*170,hip[1]-cos(L)*170); sk=st.get('skirt')
    def leg(f,col,sc,d):
        a=(f[0],f[1]-24)
        if not sk: h=(d,hip[1]); limb(c,[h,ik(h,a,126,122),a],38 if not st.get('frock') else 30,col)
        shoe(c,a,f[2],sc)
    def arm(o,A,colS,colH,w=34):
        u,e=A; el=(o[0]+92*sin(u),o[1]+92*cos(u)); ha=(el[0]+84*sin(u+e),el[1]+84*cos(u+e)); limb(c,[o,el],w,colS); limb(c,[el,ha],w-4,colH if st.get('frock') or sk else colS); c.arc(ha[0]+8*sin(u+e),ha[1]+8*cos(u+e),19,0,2*pi); fillink(c,colH,5); return ha
    AF=armF or swing(P,run); AN=armN or swing(P,run,-1)
    hf=arm((sh[0]-12,sh[1]+26),AF,st['topd'],SKF); out['far']=c.user_to_device(*hf)
    if hold and (lan is not None or hold=='slipper'): c.save(); c.translate(hf[0]+12,hf[1]+(30 if hold=='slipper' else 26)); prop(c,hold,1.0,t); c.restore()
    leg(P['far'],st.get('legd'),(.28,.15,.09),-6); leg(P['near'],st.get('leg'),(.38,.20,.12),6)
    hm=P['hem']; k=.95 if sk else .42; fx=max(P['near'][0],P['far'][0])*k; bx=min(P['near'][0],P['far'][0])*k; dy=232+0*hm if sk else (92 if st.get('frock') else 104); w=64 if sk else (74 if st.get('frock') else 54)
    dy=min(dy,-hip[1]-26); lw=56 if sk else 0
    c.move_to(sh[0]-46,sh[1]+4); c.curve_to(sh[0]-20,sh[1]-18,sh[0]+22,sh[1]-18,sh[0]+46,sh[1]+6); c.curve_to(sh[0]+58,sh[1]+80,hip[0]+48,hip[1]-30,hip[0]+w+fx,hip[1]+dy); c.curve_to(hip[0]+20,hip[1]+dy+16+6*hm,hip[0]-20,hip[1]+dy+8-6*hm,hip[0]-w+bx,hip[1]+dy+2); c.curve_to(hip[0]-50,hip[1]-20,sh[0]-58,sh[1]+80,sh[0]-46,sh[1]+4); c.close_path(); fillink(c,st['top'])
    rgb(c,st['topd'],.9); c.set_line_width(5); c.move_to(hip[0]+18,hip[1]+16); c.curve_to(hip[0]+24,hip[1]+60,hip[0]+24+fx*.5,hip[1]+dy*.7,hip[0]+26+fx*.6,hip[1]+dy-6); c.stroke()
    if sk: c.move_to(sh[0]-34,sh[1]+2); c.curve_to(sh[0]+10,sh[1]+60,hip[0]+30,hip[1]-60,hip[0]+46,hip[1]+6); c.line_to(hip[0]+38,hip[1]+40); c.curve_to(hip[0]-10,hip[1]-20,sh[0]-50,sh[1]+100,sh[0]-46,sh[1]+20); c.close_path(); fillink(c,st['cloth'],5)
    else: c.move_to(sh[0]+22,sh[1]+14); c.line_to(sh[0]+24,sh[1]+78); c.stroke()
    c.save(); c.translate(sh[0]+4,sh[1]-8); limb(c,[(0,4),(2+30*sin(L)*.3,-22)],34,SKF,5); c.translate(4+22*sin(L),-78); c.rotate(P['sway']+.04*brow+tilt+L*.35); hd=st.get('head',1); c.translate(0,-(hd-1)*50); c.scale(hd,hd); f=mix(1,-1,turn)
    hair_back(c,st,f)
    if st['hair']!='pallu': c.arc(-48*f if abs(f)>.2 else 0,8,15,0,2*pi); fillink(c,SKF,5)
    c.save(); c.scale(1,1.1); c.arc(0,0,60,0,2*pi); c.restore(); fillink(c,SK); hair_front(c,st,f); face(c,st,f,look,eye,brow,mouth,smile,ly); c.restore()
    if st.get('muff'):
        limb(c,[(sh[0]-30,sh[1]-2),(sh[0]+2,sh[1]+12),(sh[0]+34,sh[1]-2)],26,st['muff']); w=14*sin(t*5)+10*hm+(60 if run else 0); limb(c,[(sh[0]-26,sh[1]+6),(sh[0]-50-w*.4,sh[1]+50-w*.2),(sh[0]-54-w,sh[1]+96-w*.5)],22,(.58,.15,.14))
    if hold and lan is None and hold!='slipper': u,e=AN; q=(sh[0]+10+92*sin(u)+92*sin(u+e),sh[1]+28+92*cos(u)+92*cos(u+e)); c.save(); c.translate(q[0]+4,q[1]+(16 if hold!='stick' else 40)); prop(c,hold,1.0 if hold!='stick' else 1.6,t); c.restore(); out['far']=c.user_to_device(*q)
    ha=arm((sh[0]+10,sh[1]+28),AN,st['arm'],SK); out['near']=c.user_to_device(*ha)
    if lan is not None: c.save(); c.translate(ha[0]+4,ha[1]+14); out['lamp']=lantern(c,.16*sin(t*4.2)+.1*hm+(.3 if run else 0),lan); c.restore()
    c.restore(); return out
def ghost(c,x,y,s,arm,t,part=0,step=0):
    "the woman in white; part 0..1 opens her hair and shows Kamla Kaki's face"
    c.save(); c.translate(x,y); c.scale(s,s); SA,SS=(.62,.66,.74),(.44,.48,.58); w=6*sin(t*1.7)+14*step
    c.move_to(-46,-430); c.curve_to(-70,-250,-92+w,-120,-104+w,-6); c.curve_to(-50,10,40,-14,104+w,0); c.curve_to(84,-130,64,-260,46,-430); c.close_path(); fillink(c,SA); rgb(c,SS); c.set_line_width(6)
    for q in (-46,-8,34): c.move_to(q*.4,-330); c.curve_to(q*.7,-200,q+w,-120,q*1.3+w,-14); c.stroke()
    hs=tuple(mix(a,b,part) for a,b in zip((.62,.60,.62),SK)); a=mix(.12,1.45,arm); el=(-40-96*sin(a),-400+96*cos(a)); ha=(el[0]-88*sin(a+.12*arm),el[1]+88*cos(a+.12*arm)); limb(c,[(40,-396),(74,-306),(66,-214+6*sin(t*2))],34,SS); [limb(c,[(66,-206),(66+q*13*(1-.5*part),-176),(66+q*15*(1-.5*part),mix(-146,-172,part))],6,hs,4) for q in (-1,0,1)]; limb(c,[(-40,-400),el],36,SA); limb(c,[el,ha],22,hs)
    for q in ((-.35,0,.35) if arm<.5 else (0,)): limb(c,[ha,(ha[0]-(34+14*arm)*(1-.55*part)*sin(a+q),ha[1]+(34+14*arm)*(1-.55*part)*cos(a+q))],8,hs,4)
    c.save(); c.translate(0,-486); c.rotate(-.16*arm); c.save(); c.scale(1,1.15); c.arc(0,0,54,0,2*pi); c.restore(); fillink(c,tuple(mix(p,q,part) for p,q in zip((.60,.58,.61),SK)))
    if part>.15: c.push_group(); c.save(); c.translate(15,4); c.scale(.92,.92); face(c,dict(grey=1,wrinkle=1,skirt=1),-1,0,.05 if 0<=t%2.6-1.5<.12 else 1,.05,0,1); c.restore(); c.pop_group_to_source(); c.paint_with_alpha(ez(part,.15,.8))
    if part<.9:                                                                    # disguise: sockets, one staring eye, dark cracks
        c.push_group()
        for q in (-1,1): c.save(); c.translate(q*21,-2); c.scale(1,1.25); g=C.RadialGradient(0,0,5,0,0,22); g.add_color_stop_rgba(0,.01,.01,.02,1); g.add_color_stop_rgba(.6,.02,.02,.04,.95); g.add_color_stop_rgba(1,.05,.05,.08,0); c.set_source(g); c.arc(0,0,22,0,2*pi); c.fill(); c.restore()
        c.arc(-21,-1,9,0,2*pi); rgb(c,(.96,.95,.88)); c.fill(); c.arc(-23,-1,2.6,0,2*pi); rgb(c,(0,0,0)); c.fill()
        rgb(c,(.10,.09,.14),.8); c.set_line_width(2.4)
        for q in ((-30,16,-36,44),(-18,18,-14,48),(24,18,30,42),(18,20,12,46),(-8,-40,-14,-22)): c.move_to(q[0],q[1]); c.line_to(mix(q[0],q[2],.5)+5,mix(q[1],q[3],.5)); c.line_to(q[2],q[3]); c.stroke()
        c.move_to(-17,36); c.curve_to(-8,30,8,30,17,36); c.curve_to(10,46,-10,46,-17,36); c.close_path(); rgb(c,(.02,.01,.02)); c.fill()
        c.pop_group_to_source(); c.paint_with_alpha(1-part)
    k=tuple(mix(a,b,part) for a,b in zip((.07,.06,.09),(.42,.42,.46))); o=26*part
    c.move_to(-6,-74); c.curve_to(-90-o*.3,-70,-76-o,40,-88-o+w,250); c.curve_to(-60-o,262,-48-o,200,-40-o*.8,120); c.curve_to(-36-o*.7,30,-40-o*.4,-20,-4,-44-o*.3); c.curve_to(38+o*.4,-22,38+o*.7,30,40+o*.8,120); c.curve_to(48+o,210,66+o,250,86+o+w,240); c.curve_to(76+o,40,92+o*.3,-70,-6,-74); c.close_path(); fillink(c,k,4)
    if part<.9: c.push_group(); strands(c,-50,50,-66,210,13,t,8,5,(.05,.04,.07)); strands(c,-84,-46,60,330,8,t,9,7,(.05,.04,.07)); strands(c,46,84,60,330,8,t+1,10,7,(.05,.04,.07)); c.pop_group_to_source(); c.paint_with_alpha(1-part)
    c.restore(); c.restore()
def strands(c,x0,x1,y0,ln,n,t,seed,w=7,col=(.05,.05,.07),spread=0):
    r=np.random.default_rng(seed); c.set_line_cap(C.LINE_CAP_ROUND); rgb(c,col)
    for i in range(n):
        x=mix(x0,x1,(i+r.random())/n); l=ln*r.uniform(.55,1.1); q=r.uniform(-1,1); s=14*sin(t*2.1+q*5)
        c.move_to(x,y0); c.curve_to(x+q*20,y0+l*.35,x+q*30+s*.5+spread*(x-(x0+x1)/2)*.004,y0+l*.7,x+q*16+s,y0+l); c.set_line_width(w*r.uniform(.5,1)); c.stroke()
def horror(c,x,y,s,jaw,t):
    "the REAL ghost, close up: hollow eyes, cracked grey skin, a jaw that opens too far. No blood."
    tw=(5 if int(t*14)%5==0 else 0); c.save(); c.translate(x+tw,y); c.scale(s,s); c.rotate(.05*sin(t*3)+(.09 if int(t*11)%7==0 else 0)); j=150*jaw
    c.move_to(-170,-230); c.curve_to(-300,-60,-300,260,-330,620); c.line_to(330,620); c.curve_to(300,240,290,-80,170,-230); c.curve_to(90,-320,-90,-320,-170,-230); c.close_path(); rgb(c,(.03,.03,.05)); c.fill()
    def shape(): c.move_to(-128,-120); c.curve_to(-140,-250,140,-250,128,-120); c.curve_to(140,-10,112,70,84,130+j*.5); c.curve_to(56,206+j,-56,206+j,-84,130+j*.5); c.curve_to(-112,70,-140,-10,-128,-120); c.close_path()
    shape(); g=C.RadialGradient(0,40,20,0,0,260); g.add_color_stop_rgb(0,.74,.77,.74); g.add_color_stop_rgb(.6,.50,.55,.55); g.add_color_stop_rgb(1,.22,.26,.30); c.set_source(g); c.fill_preserve(); rgb(c,INK); c.set_line_width(6); c.stroke()
    c.save(); shape(); c.clip()
    for q in (-1,1):                                                              # sunken cheeks
        g=C.RadialGradient(q*92,60+j*.3,5,q*92,60+j*.3,85); g.add_color_stop_rgba(0,.06,.08,.12,.75); g.add_color_stop_rgba(1,.06,.08,.12,0); c.set_source(g); c.paint()
    r=np.random.default_rng(5); c.set_line_cap(C.LINE_CAP_ROUND)
    for i in range(20):                                                           # cracks / dark veins from the eyes
        q=-1 if i%2 else 1; X,Y=q*54+r.uniform(-18,18),-48+r.uniform(-10,22); a=r.uniform(.9,2.2) if r.random()>.35 else r.uniform(-2.4,-.7); c.move_to(X,Y)
        for k in range(5): a+=r.uniform(-.55,.55); X+=20*cos(a); Y+=20*sin(a); c.line_to(X,Y)
        c.set_line_width(r.uniform(1.5,4)); rgb(c,(.10,.10,.16),.75); c.stroke()
    for q in (-1,1):                                                              # hollow eyes
        c.save(); c.translate(q*54,-48); c.rotate(q*.16); c.scale(1,1.22); g=C.RadialGradient(0,0,20,0,0,52); g.add_color_stop_rgba(0,0,0,.01,1); g.add_color_stop_rgba(.68,.01,.01,.02,1); g.add_color_stop_rgba(1,.05,.06,.09,0); c.set_source(g); c.arc(0,0,54,0,2*pi); c.fill(); c.restore()
        c.move_to(q*50,-6); c.curve_to(q*56,40,q*44,70,q*50,118+j*.4); c.set_line_width(8); rgb(c,(.02,.02,.04),.85); c.stroke()
    rgb(c,(.12,.13,.17),.8); c.set_line_width(5); c.move_to(-12,26); c.line_to(-7,42); c.move_to(12,26); c.line_to(7,42); c.stroke()
    top,bot=74,104+j*1.12; c.move_to(-66,top+6); c.curve_to(-30,top-14,30,top-14,66,top+6); c.curve_to(62,mix(top,bot,.8),34,bot+10,0,bot+10); c.curve_to(-34,bot+10,-62,mix(top,bot,.8),-66,top+6); c.close_path(); rgb(c,(.015,.01,.02)); c.fill_preserve(); rgb(c,(.16,.15,.19)); c.set_line_width(7); c.stroke()
    for i in range(8): X=-52+i*15; h=r.uniform(13,30)*min(1,.3+jaw); c.move_to(X-7,top-1); c.line_to(X+r.uniform(-3,3),top+h); c.line_to(X+7,top-1); c.close_path(); rgb(c,(.74,.72,.60)); c.fill()
    for i in range(6): X=-36+i*14.5; h=r.uniform(10,24)*min(1,.3+jaw); c.move_to(X-6,bot+5); c.line_to(X,bot+3-h); c.line_to(X+6,bot+5); c.close_path(); rgb(c,(.66,.64,.53)); c.fill()
    c.restore(); strands(c,-172,-78,-226,760,26,t,3,11); strands(c,78,172,-226,760,26,t+2,4,11); strands(c,-90,96,-238,250,12,t,6,5)
    e=[c.user_to_device(q*54+2*sin(t*40),-46) for q in (-1,1)]
    for q in (-1,1):                                                              # clawed hands reaching out
        hx,hy=q*(250-40*jaw),330-70*jaw; c.save(); c.translate(hx,hy); c.rotate(q*(.25+.08*sin(t*9))); c.scale(q,1); limb(c,[(40,330),(8,90)],46,(.40,.44,.46)); c.save(); c.scale(1,1.15); c.arc(0,50,44,0,2*pi); c.restore(); fillink(c,(.48,.52,.53))
        for i,(a,l) in enumerate(((-2.75,78),(-2.05,118),(-1.66,134),(-1.28,124),(-.85,100))):
            b=(30*cos(a),36+24*sin(a)); m=(b[0]+l*.55*cos(a),b[1]+l*.55*sin(a)); n=(m[0]+l*.55*cos(a-.38),m[1]+l*.55*sin(a-.38)); limb(c,[b,m,n],17,(.52,.56,.56),5); c.move_to(n[0]-6,n[1]+4); c.line_to(n[0]+34*cos(a-.5),n[1]+34*sin(a-.5)); c.line_to(n[0]+7,n[1]+5); c.close_path(); rgb(c,(.05,.05,.07)); c.fill()
        c.restore()
    c.restore(); return e
