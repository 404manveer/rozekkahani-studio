import sys,json,subprocess
from multiprocessing import Pool
import soundfile as sf
from rig import *
TL=json.load(open('timeline.json')); END=TL[-1]['t1']; SP={}
WX,WY=560,640                                                              # the lit window of the haveli front
def front():
    s,c=surf(1400,H); g=C.LinearGradient(0,0,0,1500); [g.add_color_stop_rgb(p,*q) for p,q in ((0,(.08,.10,.22)),(.6,(.22,.28,.46)),(1,(.46,.50,.62)))]; c.set_source(g); c.paint()
    for _ in range(120): c.arc(rng.uniform(0,1400),rng.uniform(0,600),rng.uniform(1,3),0,2*pi); rgb(c,(1,1,.9),rng.uniform(.2,.8)); c.fill()
    g=C.RadialGradient(1130,250,40,1130,250,420); g.add_color_stop_rgba(0,.95,.95,.85,.6); g.add_color_stop_rgba(1,.8,.85,1,0); c.set_source(g); c.paint(); c.arc(1130,250,84,0,2*pi); rgb(c,(.98,.96,.86)); c.fill()
    tree(c,60,1420,1050,(.10,.11,.18),21); tree(c,1330,1420,960,(.10,.11,.18),22)
    k,k2=(.30,.27,.36),(.23,.21,.30); c.rectangle(210,520,980,900); fillink(c,k,7)
    for q in (210,560,1000): c.rectangle(q,390,190,200); fillink(c,k2,6); c.arc(q+95,390,95,pi,2*pi); c.close_path(); fillink(c,k,6); c.rectangle(q+88,250,14,50); fillink(c,k2,4)
    c.rectangle(190,560,1020,26); fillink(c,k2,5); c.rectangle(190,900,1020,26); fillink(c,k2,5)
    for y in (WY,980):
        for x in (300,WX,820,1050):
            if y==980 and x in (WX,820): continue
            c.rectangle(x-14,y+4,118,190); fillink(c,k2,5); c.move_to(x,y+180); c.line_to(x,y+40); c.curve_to(x,y-20,x+90,y-20,x+90,y+40); c.line_to(x+90,y+180); c.close_path(); fillink(c,(.06,.06,.11),5)
            for q in (30,60): c.move_to(x+q,y+2); c.line_to(x+q,y+180); c.set_line_width(4); rgb(c,INK); c.stroke()
    c.move_to(590,1420); c.line_to(590,1120); c.curve_to(590,1000,810,1000,810,1120); c.line_to(810,1420); c.close_path(); fillink(c,k2,7); c.rectangle(618,1140,82,280); fillink(c,(.26,.17,.14),5); c.rectangle(700,1140,82,280); fillink(c,(.26,.17,.14),5)
    rgb(c,(.13,.11,.17)); c.set_line_width(4)
    for x,y in ((330,1180),(1080,760),(480,840),(930,1200)):
        for _ in range(3):
            X,Y,a=x,y,rng.uniform(0,6); c.move_to(X,Y)
            for _ in range(6): a+=rng.uniform(-.7,.7); X+=26*cos(a); Y+=26*sin(a); c.line_to(X,Y)
            c.stroke()
    g=C.LinearGradient(0,1400,0,H); g.add_color_stop_rgb(0,.36,.34,.38); g.add_color_stop_rgb(1,.56,.48,.42); c.set_source(g); c.rectangle(0,1415,1400,600); c.fill(); c.move_to(600,1418); c.line_to(800,1418); c.line_to(1250,H); c.line_to(150,H); c.close_path(); rgb(c,(.56,.49,.44)); c.fill()
    for i in range(160): x,y=rng.uniform(0,1400),1430+480*rng.random()**1.2; r=mix(2,11,(y-1430)/480); c.save(); c.translate(x,y); c.scale(1.7,.6); c.arc(0,0,r,0,2*pi); c.restore(); rgb(c,(.32,.28,.29)); c.fill()
    for x in list(range(0,560,17))+list(range(850,1400,17)): h=rng.uniform(30,110); q=rng.uniform(-22,22); c.move_to(x,1450); c.curve_to(x,1430,x+q*.4,1450-h*.7,x+q,1450-h); c.set_line_width(5); rgb(c,(.18,.22,.21)); c.stroke()
    return grain(s,.13)
def court():
    s,c=surf(3300,H); c.set_source_surface(SP['sky'],-60,0); c.rectangle(0,0,1400,H); c.fill(); tree(c,190,1300,900,(.12,.14,.23),31); tree(c,980,1300,820,(.12,.14,.23),33)
    c.rectangle(-10,1090,1300,400); fillink(c,(.42,.36,.37)); rgb(c,(.33,.27,.29)); c.set_line_width(4)
    for r in range(7):
        for q in range(12): c.rectangle(q*118-(r%2)*59,1090+r*56,118,56); c.stroke()
    c.rectangle(-10,1070,1310,30); fillink(c,(.48,.42,.42))
    c.save(); c.translate(1380,0); c.rectangle(-130,0,2100,H); rgb(c,(.46,.38,.38)); c.fill(); rgb(c,(.38,.30,.31)); c.set_line_width(4)
    for r in range(27):
        for q in range(18): x=-130+q*118-(r%2)*59; c.rectangle(max(-130,x),r*56,118,56); c.stroke()
    for _ in range(20): x,y=rng.uniform(-60,1900),rng.uniform(0,1300); c.save(); c.translate(x,y); c.scale(1.7,1); c.arc(0,0,rng.uniform(40,110),0,2*pi); c.restore(); rgb(c,(.55,.47,.44),.4); c.fill()
    c.rectangle(-150,0,34,1480); fillink(c,(.40,.33,.35),6); c.rectangle(-1400,1470,3400,H); fillink(c,(.55,.47,.42)); c.rectangle(300,1470,900,56); fillink(c,(.62,.54,.48)); c.rectangle(240,1526,1020,64); fillink(c,(.57,.49,.44))
    def arch(x,y,w,h): c.move_to(x,y+h); c.line_to(x,y+w*.45); c.curve_to(x,y+w*.12,x+w*.3,y+w*.1,x+w*.5,y-w*.12); c.curve_to(x+w*.7,y+w*.1,x+w,y+w*.12,x+w,y+w*.45); c.line_to(x+w,y+h); c.close_path()
    arch(400,470,640,1000); fillink(c,(.66,.50,.38),8); arch(440,540,560,930); fillink(c,(.52,.36,.28),7); arch(480,600,480,870); fillink(c,(.03,.03,.06),7)
    rgb(c,(.20,.27,.22)); c.set_line_width(8)
    for x0 in (120,330,1100,1500): c.move_to(x0,0); [c.line_to(x0+24*sin(y/80+x0),y) for y in range(0,640+x0//5,18)]; c.stroke(); [(c.arc(x0+24*sin(y/80+x0)+rng.uniform(-26,26),y,rng.uniform(9,18),0,2*pi),c.fill()) for y in range(0,640+x0//5,26)]
    c.restore()
    for i in range(200): x,y=rng.uniform(0,3300),1600+310*rng.random(); c.save(); c.translate(x,y); c.scale(1.7,.6); c.arc(0,0,rng.uniform(3,10),0,2*pi); c.restore(); rgb(c,(.40,.33,.31)); c.fill()
    return grain(s,.15)
def pit():
    s,c=surf(W,H); rgb(c,(.40,.38,.40)); c.paint()
    for r in range(24):
        for q in range(-1,11):
            x0=q*130-(r%2)*65; f=lambda x:540+620*sin(cl((x-540)/620,-1,1)*1.35)/sin(1.35); y=r*82; y1=y+40*(1-((x0-540)/600)**2); c.move_to(f(x0),y1); c.line_to(f(x0+124),y+40*(1-((x0+124-540)/600)**2)); c.line_to(f(x0+124),y+76+40*(1-((x0+124-540)/600)**2)); c.line_to(f(x0),y1+76); c.close_path(); v=rng.uniform(.8,1.1); fillink(c,(.46*v,.42*v,.42*v),4)
    g=C.LinearGradient(0,0,W,0); [g.add_color_stop_rgba(p,.02,.02,.05,a) for p,a in ((0,.85),(.3,.1),(.7,.1),(1,.85))]; c.set_source(g); c.paint()
    c.save(); c.translate(540,1690); c.scale(1,.2); c.arc(0,0,640,0,2*pi); c.restore(); fillink(c,(.36,.31,.29)); return grain(s,.18)
def init():
    for k,f in (('sky',sky),('far',far),('lane',lane),('front',front),('court',court),('pit',pit)): SP[k]=f()
    n=cv2.resize(np.random.default_rng(9).random((12,34)).astype(np.float32),(1020,240),interpolation=cv2.INTER_CUBIC); SP['fog']=cv2.GaussianBlur(np.clip((n-.35)*1.7,0,1),(0,0),9); SP['m']={}
    for s in TL:
        for q in s['clips']: a,r=sf.read(q['f']); h=r//30; e=np.array([np.sqrt(np.mean(a[i*h:(i+1)*h]**2)) for i in range(len(a)//h)]); SP['m'][q['f']]=e/e.max()
def put(c,k,x=0,y=0): c.set_source_surface(SP[k],x,y); c.paint()
def cam(c,x,y,z,w,shake=0,t=0):
    x=cl(x,540/z,w-540/z); y=cl(y,960/z,H-960/z); c.translate(W/2+shake*sin(t*71),H/2+shake*sin(t*83+1)); c.scale(z*(1+shake/500),z*(1+shake/500)); c.translate(-x,-y)
def talk(S,t,who):
    for q in S['clips']:
        if q['v']==who and 0<=t-q['t']<q['d']: e=SP['m'][q['f']]; return float(e[min(len(e)-1,int((t-q['t'])*30))])
    return 0
def shadow(c,x,y,s,dx=-60): c.save(); c.translate(x+dx*s,y+6*s); c.scale(130*s,16*s); c.arc(0,0,1,0,2*pi); c.restore(); rgb(c,(.06,.05,.10),.5); c.fill()
def door(c,op):
    for sd in (0,1):
        w=236*cos(op*1.28); x=1862 if sd==0 else 2338-w; c.rectangle(x,770,w,698); fillink(c,(.42,.25,.17),6); rgb(c,(.27,.15,.11)); c.set_line_width(5)
        for q in (.33,.66): c.move_to(x+w*q,770); c.line_to(x+w*q,1468); c.stroke()
        for yy in (880,1120,1350): c.rectangle(x,yy,w,26); fillink(c,(.33,.24,.19),4)
def inner(c,a):
    c.save(); c.rectangle(1862,470,476,1000); c.clip(); g=C.RadialGradient(2100,1040,40,2100,1040,480); g.add_color_stop_rgba(0,.42,.56,.82,.8*a); g.add_color_stop_rgba(1,.1,.12,.25,0); c.set_source(g); c.paint(); c.restore()
def well(c,part,rope=None):
    x,y=560,1650
    if part=='back':
        for q in (-185,185): c.rectangle(x+q-13,y-560,26,420); fillink(c,(.34,.23,.17),6)
        c.rectangle(x-240,y-580,480,30); fillink(c,(.38,.26,.19),6); c.arc(x,y-520,34,0,2*pi); fillink(c,(.30,.21,.16),6); c.save(); c.translate(x,y-170); c.scale(1,.24); c.arc(0,0,215,0,2*pi); c.restore(); fillink(c,(.03,.03,.06),7)
        c.set_line_width(7); rgb(c,(.70,.58,.40)); c.move_to(x,y-520); c.line_to(x,y-(rope or 150)); c.stroke()
    else:
        c.move_to(x-215,y-170); c.curve_to(x-200,y-100,x+200,y-100,x+215,y-170); c.line_to(x+205,y); c.curve_to(x+150,y+58,x-150,y+58,x-205,y); c.close_path(); fillink(c,(.52,.47,.46),7); c.save(); c.move_to(x-215,y-170); c.curve_to(x-200,y-100,x+200,y-100,x+215,y-170); c.line_to(x+205,y); c.curve_to(x+150,y+58,x-150,y+58,x-205,y); c.close_path(); c.clip(); rgb(c,(.36,.31,.33)); c.set_line_width(4)
        for r in range(4):
            yy=y-128+r*52; c.move_to(x-215,yy-40); c.curve_to(x-200,yy+18,x+200,yy+18,x+215,yy-40); c.stroke()
            for q in range(-3,4): X=x+q*66+(r%2)*33; Y=yy+8-((X-x)/215)**2*42; c.move_to(X,Y); c.line_to(X,Y+50); c.stroke()
        c.restore(); c.save(); c.translate(x,y-170); c.scale(1,.24); c.arc(0,0,222,0,pi); c.restore(); c.set_line_width(16); rgb(c,(.60,.55,.53)); c.stroke()
def window(c,lit,t,who=None):
    if lit>0:
        c.save(); c.move_to(WX,WY+180); c.line_to(WX,WY+40); c.curve_to(WX,WY-20,WX+90,WY-20,WX+90,WY+40); c.line_to(WX+90,WY+180); c.close_path(); c.clip(); rgb(c,(1,.70,.28),lit); c.paint()
        if who is not None:
            x=WX+who; rgb(c,(.03,.02,.04)); c.save(); c.translate(x,WY+66); c.scale(1,1.25); c.arc(0,0,23,0,2*pi); c.restore(); c.fill(); c.move_to(x-26,WY+60); c.curve_to(x-42,WY+110,x-40,WY+150,x-44,WY+200); c.line_to(x+44,WY+200); c.curve_to(x+40,WY+150,x+42,WY+110,x+26,WY+60); c.close_path(); c.fill()
        c.restore()
        for q in (30,60): c.move_to(WX+q,WY+2); c.line_to(WX+q,WY+180); c.set_line_width(4); rgb(c,INK); c.stroke()
blink=lambda t,o=0: .05 if (t+o)%2.9<.11 else 1
D=lambda c,x,y:c.user_to_device(x,y)
def frame(i):
    t=i/FPS; S=next((s for s in TL if t<s['t1']),TL[-1]); n=S['n']; u=t-S['t0']; d=S['t1']-S['t0']; k=u/d; s,c=surf(W,H); rgb(c,(.02,.02,.05)); c.paint()
    L=[]; eyes=[]; amb=(.46,.52,.76); sky=0; foga,fogy=.24,1300; sepia=0; warm=lambda p,R=400,g=1:L.append((p[0],p[1],R,g*(1+.05*sin(t*23)+.04*sin(t*37+1)),(.86,.50,.18))); cold=lambda p,R,g:L.append((p[0],p[1],R,g,(.14,.28,.46))); lamp=lambda r,R=400,g=1:warm(r['lamp'],R,g)
    if n==1:
        cam(c,mix(700,640,k),mix(960,900,k),mix(1,1.10,ez(k,0,1)),1400); put(c,'front'); who=45 if 1.0<u else None; window(c,.8+.2*sin(t*13)*sin(t*5),t,who); cad=.95; st=1.7; dd=min(u,st); x=60+SPEED(WALK,cad)*.95*dd; a=1-ez(u,st-.3,st+.2); P=gait(dd*cad,WALK,a); fr=ez(u,.9,1.2)
        shadow(c,x,1770,.95); lamp(person(c,'raghu',x,1770,.95,1,P,eye=blink(t),brow=fr,armN=(.85,.95),t=t,lan=1,tilt=-.16*fr,ly=-1.2*fr),360); warm(D(c,WX+45,WY+90),150,.8); sky=.4
        if u>2.3: eyes=[(D(c,WX+45+q,WY+62),2,ez(u,2.3,2.6)) for q in (-8,8)]
    elif n==2:
        cam(c,520,1420,mix(1.75,1.9,k),1400); put(c,'front'); b=ez(u,.1,.8); up=ez(u,1.5,2.2); q=b*(1-up); P=dict(STAND); P.update(lean=.95*q+.04,bob=95*q); 
        if up<.05: slipper(c,610,1768,1,.1)
        shadow(c,470,1770,.95); lamp(person(c,'raghu',470,1770,.95,1,P,eye=blink(t),brow=.2+.8*up,armN=(1.35-.5*b,.5),armF=(mix(.1,.25,b)+1.0*up,.15+.75*up),t=t,lan=1,ly=1.2*(1-up)+.8*up,hold='slipper' if up>=.05 else None),430)
    elif n==3:
        rx=1130+SPEED(WALK,.9)*1.1*u; cx=mix(1500,rx+130,ez(u,.8,2.4)); cam(c,cx,1050,mix(1.12,1.2,k),3000); put(c,'sky',cx-600); put(c,'far',300+(cx-1500)*.7); put(c,'lane'); sky=.35
        for j,(w,x0,y,o) in enumerate((('man',2650,1560,.1),('bai',3080,1600,.55),('old',2130,1640,.3))):
            cad=1.4+.08*j; x=x0-SPEED(RUN,cad)*ST[w]['sc']*u*1.04; shadow(c,x,y,1); person(c,w,x,y,1.04,-1,gait(u*cad+o,RUN),brow=1,mouth=max(.35,talk(S,t,'hm_psi')) if w=='old' else .5+.3*sin(t*9+j),t=t,run=True)
            for q in range(3): c.arc(x+70+q*34,y-6-q*7,9+7*q,0,2*pi); rgb(c,(.75,.68,.62),.35-.1*q); c.fill()
        x=1130+SPEED(WALK,.9)*1.1*u; shadow(c,x,1720,1.1); lamp(person(c,'raghu',x,1720,1.1,1,gait(u*.9),eye=blink(t),brow=.35,armN=(.85,.95),t=t,lan=1),430)
    elif n==4:
        cam(c,1500,1000,1.5,3300); put(c,'court'); c.identity_matrix(); rgb(c,(.02,.02,.05),.62); c.paint(); fl=mix(.95,.34,ez(k,.15,.85))*(1-.35*(sin(t*17)>.72)); c.translate(545,560); c.scale(7.2,7.2); limb(c,[(-95,-14),(-8,-10)],40,(.36,.50,.58)); c.arc(0,-6,19,0,2*pi); fillink(c,SK,4); warm(lantern(c,.07*sin(t*2.2),fl),430,.35+.8*fl); amb=(.42,.46,.62); foga=0
        for q in range(-1,2): limb(c,[(q*9,-12),(q*9,8)],9,SK,3)
    elif n==5:
        cam(c,2020,1010,mix(1.12,1.3,k),3300); put(c,'court'); op=ez(u,.5,2.7); inner(c,op*.5); door(c,op); shadow(c,1700,1720,1); lamp(person(c,'raghu',1700,1720,1,1,STAND,eye=blink(t),brow=.5+.4*op,armN=(1.0,.8),t=t,lan=.75),380); cold(D(c,2100,1100),300,op*.6)
        if op>.75 and u<2.86: eyes=[(D(c,2100+q,950),4,ez(op,.75,1)) for q in (-24,24)]
    elif n==6:
        z=mix(1.35,2.35,ez(u,.1,.75)); cam(c,2100,mix(1080,930,ez(u,.1,.75)),z,3300,5*(1-ez(u,.3,1)),t); put(c,'court'); inner(c,1); door(c,1); tw=int(t*12)%6==0; ghost(c,2100+(9 if tw else 0),1468,1.18*(1+.02*tw),.05,t); cold(D(c,2100,980),330,.75+.35*(sin(t*29)>.3)); amb=(.34,.40,.62); foga=.1
    elif n==7:
        cam(c,1700,1235,mix(2.25,2.45,k),3300); put(c,'court'); r=person(c,'raghu',1690+2*sin(t*45),1720,1,1,dict(STAND,lean=-.05),eye=blink(t),brow=1,mouth=talk(S,t,'hm_psi'),armN=(1.2+.02*sin(t*41),1.0),t=t,lan=.7); lamp(r,430); cold((1080,700),330,.5)
    elif n==8:
        a=ez(u,.7,1.9); st=ez(u,0,1.2); cam(c,mix(2080,1990,k),1050,mix(1.35,1.6,k),3300); put(c,'court'); inner(c,1); door(c,1); gx=mix(2100,2200,st); gy=mix(1468,1560,st); tw=int(t*12)%7==0; shadow(c,1730,1720,1); lamp(person(c,'raghu',1730+1.5*sin(t*43),1720,1,1,dict(STAND,lean=-.08),eye=1,brow=1,mouth=.3,armN=(1.0,.8),t=t,lan=.68),360); ghost(c,gx+(7 if tw else 0),gy,1.18,a,t,0,sin(u*7)*(1-st)); cold(D(c,gx,1000),300,.7)
    elif n==9:
        cam(c,1730,1230,mix(2.0,2.1,k),3300); put(c,'court'); r=person(c,'raghu',1730,1720,1,1,STAND,eye=mix(1,.62,ez(u,1.7,2.1)),brow=mix(.9,0,ez(u,.4,1.6)),armN=(mix(1.0,1.3,k),mix(.8,1.0,k)),t=t,lan=.62,look=mix(0,.8,k),ly=.9*k); lamp(r,430); m=ez(u,.15,.6)*(1-ez(u,d-.45,d-.1))
        c.identity_matrix(); c.push_group(); c.arc(330,430,250,0,2*pi); c.clip(); rgb(c,(.95,.72,.42)); c.paint(); c.translate(300,1150); person(c,'dadi',0,0,1.35,1,STAND,eye=blink(t,1),brow=.25,mouth=.3+.3*sin(t*13),armN=(1.7,.9),t=t); person(c,'girl',190,60,1.3,-1,STAND,eye=blink(t,2),brow=.6,smile=1,t=t); c.identity_matrix(); c.reset_clip(); c.arc(330,430,250,0,2*pi); c.set_line_width(12); rgb(c,(.98,.90,.70)); c.stroke(); [ (c.arc(520+q*42,650+q*52,26-q*7,0,2*pi),rgb(c,(.98,.90,.70)),c.fill()) for q in range(3)]; c.pop_group_to_source(); c.paint_with_alpha(m); L.append((330,430,190,1.0*m,(.6,.6,.45)))
    elif n==10:
        up=ez(u,.35,1.5); cam(c,2290,960,mix(1.0,1.06,k),3300,3*(1.55<u<1.9),t); put(c,'court'); inner(c,.8); door(c,1); sk=mix(1.18,1.85,up)
        c.push_group(); ghost(c,mix(2280,2690,up),mix(1560,1500,up),sk,1,t); pat=c.pop_group(); rgb(c,(.02,.01,.05),.15+.68*up); c.mask(pat); ghost(c,2215,1560,1.18,1,t); shadow(c,1880,1740,1.02); r=person(c,'raghu',1880,1740,1.02,1,dict(STAND,lean=-.02),eye=1,brow=mix(.2,.9,ez(u,1.5,1.9)),mouth=.35*ez(u,1.7,2),armN=(mix(1.2,2.45,up),mix(.9,.35,up)),t=t,lan=.8); lamp(r,520,1.1)
    elif n==11:
        cam(c,1960,1160,mix(1.75,1.62,k),3300); put(c,'court'); inner(c,.8); door(c,1); ghost(c,2215,1560,1.18,1,t); f=ez(u,0,.8); r=person(c,'raghu',1840+60*f,1740,1.02,1,gait(f*.33,WALK,min(1,6*f*(1-f))),eye=blink(t),brow=.75,mouth=.4,armN=(mix(2.3,1.15,f),.6),t=t,lan=.6); lamp(r,430)
    elif n==12:
        m=ez(u,.9,2.9); cam(c,mix(2080,600,m),mix(1010,1330,m),mix(1.6,1.45,m),3300); put(c,'court'); inner(c,.8); door(c,1); well(c,'back'); well(c,'front'); ghost(c,2215,1560,1.18,1,t); tr=ez(u,1.0,1.5); r=person(c,'raghu',1840,1740,1.02,1,STAND,eye=blink(t),brow=.8,turn=tr,armN=(1.1,.6),t=t,lan=.5); lamp(r,400,.9); cold(D(c,560,1400),260,.55*m)
    elif n==13:
        cad=1.25; T0=1.32; v=min(u,T0); go=1-ez(u,T0-.12,T0+.2); x=1950-SPEED(RUN,cad)*1.02*v; P=gait(v*cad,RUN,go); P['lean']=mix(.42,P['lean'],go); fl=.42*(1-.7*(sin(t*19)>.35))*(1-.4*k); cam(c,x-60,1330,1.35,3300,2*go,t); put(c,'court'); inner(c,.35); door(c,1); well(c,'back'); well(c,'front'); shadow(c,x,1740,1.02,40); lamp(person(c,'raghu',x,1740,1.02,-1,P,brow=.9,mouth=.4,armN=(1.2,.8),t=t,run=go>.5,lan=fl,ly=1-go),330,.35+1.2*fl); amb=(.42,.48,.74)
    elif n==14:
        cam(c,540,mix(1200,1240,k),mix(1.35,1.5,k),W); put(c,'pit'); g=C.LinearGradient(0,0,0,1700); g.add_color_stop_rgba(0,.75,.85,1,.45); g.add_color_stop_rgba(1,.6,.7,1,0); c.move_to(400,0); c.line_to(680,0); c.line_to(860,1700); c.line_to(220,1700); c.close_path(); c.set_source(g); c.fill(); shadow(c,540,1690,1,0); w=.35*sin(t*14); person(c,'girl',540,1690,1.55,1,dict(STAND,bob=-8*abs(sin(t*8))),eye=1,brow=.8,mouth=max(.25,talk(S,t,'girl')),armN=(1.95+w,.6),armF=(-2.05+w,-.55),t=t,tilt=-.14,ly=-1); cold(D(c,540,1200),420,1.1); amb=(.36,.42,.62); foga=.12
    elif n==15:
        up=ez(u,.35,2.3); cam(c,700,mix(1400,1330,k),1.38,3300); put(c,'court'); inner(c,.25); door(c,1); gy=mix(1900,1560,up); well(c,'back',1650-gy+330); c.save(); c.rectangle(0,0,3300,1498); c.clip(); person(c,'girl',556,gy,1.15,1,STAND,eye=blink(t),brow=.5,smile=1,armN=(2.0,1.0),armF=(-2.0,-1.0),t=t); c.restore(); well(c,'front'); pu=sin(u*7.5); c.set_line_width(7); rgb(c,(.70,.58,.40)); c.move_to(560,1130); c.line_to(870,1330+18*pu); c.stroke(); shadow(c,960,1740,1.02,40); person(c,'raghu',960,1740,1.02,-1,dict(STAND,lean=-.18-.07*pu,near=(52,0,0),far=(-58,0,0),bob=16),eye=blink(t),brow=.6,mouth=.35,armN=(1.35+.22*pu,.35),armF=(1.35-.22*pu,.45),t=t); fl=.40*(1-ez(u,1.9,2.6))*(1-.5*(sin(t*21)>.4)); c.save(); c.translate(800,1650); warm(lantern(c,0,fl),340,.25+1.5*fl); c.restore(); amb=(.54,.60,.82); sky=.15; cold(D(c,560,1350),300,.6)
        if u>1.2: eyes=[(D(c,2100+q,960),4,ez(u,1.2,1.6)) for q in (-24,24)]
    elif n==16:
        pt=ez(u,.35,1.5); cam(c,mix(1310,1330,k),1010,mix(1.95,2.15,k),3300); put(c,'court'); ghost(c,1330,1600,1.18,.12*(1-pt),t if pt<.5 else 0,pt); warm(D(c,1230,1040),420,.10+.34*pt); cold(D(c,1330,1000),300,.5*(1-pt)); foga=.08
    elif n==17:
        cam(c,1900,1000,mix(1.05,1.12,k),3300); put(c,'court'); inner(c,1); door(c,1); ghost(c,2160,1520,1.1,ez(u,.2,.9)*(1-ez(u,3.0,4.3)),t); sepia=1; cold(D(c,2160,1000),280,.5); warm((420,1250),520,.6)
        for j,(w,x0,y,o) in enumerate((('bai',1530,1650,.2),('man',1700,1720,.6),('old',1890,1790,0))):
            v=max(0,u-1.7); cad=1.6+.08*j; go=ez(v,0,.25); x=x0-SPEED(RUN,cad)*ST[w]['sc']*v; P=gait(v*cad+o,RUN) if v>.02 else dict(STAND,lean=-.06); shadow(c,x,y,1); person(c,w,x,y,1,-1 if v>.02 else 1,P,brow=.4+.6*ez(u,.7,1.1),mouth=.6*ez(u,1.0,1.3),t=t,run=v>.02,eye=1)
    elif n==18:
        w0=1000; cad=.8; v=SPEED(WALK,cad)*.95; x=w0+v*u; cam(c,x,1130,1.2,3000); put(c,'sky',x-700); put(c,'far',x*.6-700); put(c,'lane'); sky=.42; amb=(.62,.66,.84); 
        for w,o,sc,ph,kw in (('kaki',-190,.95,.3,{}),('girl',20,.95,.1,dict(armF=(-1.05,-.35),armN=(1.25,.3))),('raghu',215,.95,0,dict())): shadow(c,x+o,1660,sc); person(c,w,x+o,1660,sc,1,gait(u*cad*(1 if w!='girl' else 1.6)+ph,WALK if w!='girl' else (171,.6,60)),eye=blink(t,o*.01),brow=.1,smile=1,t=t,**kw)
        warm((540,900),700,.18)
    else:
        lt=S['clips'][0]['t']+S['clips'][0]['d']-S['t0']; js=lt+.75                 # window lights after "bahar thin"; the scare comes after the question
        a=S['clips'][0]['d']*.46
        if u<js:
            z=mix(1.0,3.3,ez(u,.2,js-.1)); cam(c,mix(700,WX+45,ez(u,0,js*.7)),mix(960,WY+100,ez(u,0,js*.8)),z,1400); put(c,'front'); lit=ez(u,a,a+.12)*(.85+.15*sin(t*17)); pos=mix(-50,45,ez(u,a+.5,a+1.5)); window(c,lit,t,pos); warm(D(c,WX+45,WY+90),110*z,.9*lit); sky=.3; amb=(.42,.48,.72)
            if u>lt+.2: eyes=[(D(c,WX+pos+q,WY+64),3*z/2,1) for q in (-8,8)]; 
            if u>js-.12: return np.zeros((H,W,3),np.uint8)
        else:
            q=u-js; jw=ez(q,.12,.6); e=horror(c,540+7*sin(t*61),mix(820,760,jw),mix(1.5,2.35,ez(q,0,.75)),jw,t); L.append((540,1150,560,1.0,(.80,.74,.62))); amb=(.34,.34,.42); foga=0; eyes=[(p,7,.8) for p in e]
            if d-u<.22: rgb(c,(0,0,0),cl(1-(d-u)/.22)); c.identity_matrix(); c.paint(); eyes=[]
    im=np.frombuffer(s.get_data(),np.uint8).reshape(H,W,4)[...,:3]; yy,xx=np.mgrid[0:240,0:135].astype(np.float32)*8; M=np.zeros((240,135,3),np.float32)+np.array([amb[2],amb[1],amb[0]],np.float32)
    if sky: M+=(np.clip((1150-yy)/700,0,1)*sky)[...,None]
    halo=np.zeros((240,135,3),np.float32)
    for x,y,R,g,col in L:
        d2=(xx-x)**2+((yy-y)*1.05)**2; M+=(np.exp(-d2/(2*R*R))*g)[...,None]*np.array(col[::-1],np.float32)
        if col[0]>.8 and col[2]<.3: halo+=(np.exp(-d2/(2*(R*.24)**2))*.36*g)[...,None]*np.array([40,120,205],np.float32)
    M*=(1-.46*np.clip(np.hypot((xx-540)/760,(yy-960)/1250)-.45,0,1))[...,None]; im=cv2.multiply(im,cv2.resize(np.clip(M*110,0,255).astype(np.uint8),(W,H)),scale=1/110)
    if foga: x0=int(t*26)%600; fh=240-fogy//8; band=cv2.resize(SP['fog'][:,x0:x0+330],(135,fh)); halo[fogy//8:]+=(band*np.sin(np.linspace(0,pi,fh))[:,None]*foga)[...,None]*np.array([128,104,88],np.float32)
    if eyes:
        e=np.zeros((960,540),np.float32); [cv2.circle(e,(int(p[0]/2),int(p[1]/2)),max(1,int(r/2+.5)),float(a),-1,cv2.LINE_AA) for p,r,a in eyes]; r=eyes[0][1]; e=e+cv2.GaussianBlur(e,(0,0),1.5+r*1.1)*2.6; im=cv2.add(im,cv2.resize(np.clip(e[...,None]*np.array([110,205,255]),0,255).astype(np.uint8),(W,H)))
    im=cv2.add(im,cv2.resize(np.clip(halo,0,255).astype(np.uint8),(W,H)))
    if sepia: g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY); im=cv2.addWeighted(im,.35,cv2.merge([cv2.convertScaleAbs(g,alpha=.62),cv2.convertScaleAbs(g,alpha=.88),cv2.convertScaleAbs(g,alpha=1.12)]),.65,8)
    if t<.25: im=cv2.convertScaleAbs(im,alpha=ez(t,-.05,.25))
    if .3<t<3.0:                                                           # small part label, only at the start
        im=im.copy(); a=ez(t,.3,.6)*(1-ez(t,2.6,3.0)); y0,x0=150,W//2-SP['lab'].shape[1]//2; Z=SP['lab']; q=im[y0:y0+Z.shape[0],x0:x0+Z.shape[1]]; al=Z[...,3:]/255*a; q[:]=(q*(1-al)+Z[...,:3]*a).clip(0,255).astype(np.uint8)
    return cv2.cvtColor(im,cv2.COLOR_BGR2RGB)
def label():
    from PIL import Image,ImageDraw,ImageFont; import glob
    im=Image.new("RGBA",(300,92),(0,0,0,0)); dr=ImageDraw.Draw(im); dr.rounded_rectangle((3,3,296,88),22,fill=(12,12,22,235),outline=(240,196,84,255),width=5); f=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",44); dr.text((150,45),"PART 1/4",font=f,fill=(255,244,214,255),anchor="mm"); a=np.array(im); SP['lab']=np.dstack([a[...,2]*(a[...,3]/255),a[...,1]*(a[...,3]/255),a[...,0]*(a[...,3]/255),a[...,3]])
if __name__=="__main__":
    init(); label()
    if sys.argv[1]=="still":
        T=[float(a) for a in sys.argv[3:]]; 
        with Pool(2) as p: ims=[cv2.resize(f,(300,533),interpolation=cv2.INTER_AREA) for f in p.imap(frame,[int(x*FPS) for x in T])]
        while len(ims)%7: ims.append(ims[0]*0)
        cv2.imwrite(sys.argv[2],cv2.cvtColor(np.vstack([np.hstack(ims[j:j+7]) for j in range(0,len(ims),7)]),cv2.COLOR_RGB2BGR))
    else:
        ff=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-i","mix.wav","-c:v","libx264","-crf","18","-preset","veryfast","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-ar","48000","-movflags","+faststart",sys.argv[2]],stdin=subprocess.PIPE)
        with Pool(2) as p:
            for f in p.imap(frame,range(int(END*FPS)),chunksize=4): ff.stdin.write(f.tobytes())
        ff.stdin.close(); ff.wait()
