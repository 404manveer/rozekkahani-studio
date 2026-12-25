"""Places. Each one is painted once by code; the camera then moves inside it."""
from rig import *
SP={}; WX,WY=560,640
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
def room():
    s,c=surf(2200,H); rgb(c,(.44,.34,.36)); c.paint()
    for q in range(0,2200,110): rgb(c,(.36,.27,.30),.55); c.rectangle(q,0,52,1330); c.fill()
    for _ in range(26): x,y=rng.uniform(0,2200),rng.uniform(0,1300); c.save(); c.translate(x,y); c.scale(1.5,1); c.arc(0,0,rng.uniform(30,120),0,2*pi); c.restore(); rgb(c,(.27,.20,.24),.35); c.fill()
    c.rectangle(0,1310,2200,34); fillink(c,(.33,.22,.18),6); rgb(c,(.40,.28,.22)); c.rectangle(0,1344,2200,700); c.fill(); rgb(c,(.27,.18,.15)); c.set_line_width(5)
    for q in range(9): y=1344+q*q*7+q*18; c.move_to(0,y); c.line_to(2200,y)
    for q in range(-14,30): c.move_to(1100+(q-8)*110,1344); c.line_to(1100+(q-8)*250,H)
    c.stroke()
    c.rectangle(290,560,330,470); fillink(c,(.33,.22,.18),8); c.rectangle(316,586,278,418); c.save(); c.clip(); c.set_source_surface(SP['sky'],-60,260); c.paint(); c.restore(); c.rectangle(316,586,278,418); rgb(c,INK); c.set_line_width(5); c.stroke()
    for q in (1,2): c.rectangle(316+q*92,586,8,418); fillink(c,(.30,.20,.17),3)
    c.rectangle(760,960,360,360); fillink(c,(.40,.25,.18),7); c.rectangle(760,1060,360,12); fillink(c,(.30,.19,.14),4); c.rectangle(905,1040,70,60); fillink(c,(.62,.50,.28),5)       # old chest
    c.rectangle(1290,600,210,270); fillink(c,(.50,.36,.20),8); c.rectangle(1312,622,166,226); fillink(c,(.20,.17,.20),4)                                                        # dark mirror
    c.rectangle(1640,650,330,664); fillink(c,(.30,.20,.17),8); c.rectangle(1668,680,274,634); fillink(c,(.22,.14,.13),6); c.arc(1910,1010,12,0,2*pi); fillink(c,(.70,.55,.28),4)   # closed door
    rgb(c,(.75,.76,.80),.35); c.set_line_width(3)
    for x0,y0,sx in ((0,0,1),(2200,0,-1),(620,560,-1)):
        for q in range(5): c.move_to(x0,y0); c.line_to(x0+sx*180*cos(q*.39),y0+180*sin(q*.39))
        for w in range(1,5): c.move_to(x0+sx*w*42,y0); [c.line_to(x0+sx*w*42*cos(q*.39),y0+w*42*sin(q*.39)) for q in range(1,5)]
        c.stroke()
    return grain(s,.16)
def corridor():
    s,c=surf(2600,H); rgb(c,(.36,.31,.38)); c.paint()
    for x in range(60,2600,520):
        c.rectangle(x-44,300,60,1070); fillink(c,(.46,.38,.42),6); c.rectangle(x-60,280,92,46); fillink(c,(.52,.44,.46),6); c.rectangle(x-60,1340,92,40); fillink(c,(.52,.44,.46),6)
        c.move_to(x+90,1370); c.line_to(x+90,760); c.curve_to(x+90,600,x+370,600,x+370,760); c.line_to(x+370,1370); c.close_path(); fillink(c,(.29,.20,.20),7); c.rectangle(x+112,780,236,590); fillink(c,(.33,.20,.16),6); rgb(c,INK); c.set_line_width(4)
        for q in (1,2,3): c.move_to(x+112+q*59,780); c.line_to(x+112+q*59,1370); c.stroke()
        c.arc(x+320,1080,10,0,2*pi); fillink(c,(.70,.55,.28),4)
    rgb(c,(.24,.20,.27)); c.rectangle(0,0,2600,230); c.fill(); c.rectangle(0,226,2600,26); fillink(c,(.40,.32,.36),6); rgb(c,(.42,.35,.36)); c.rectangle(0,1372,2600,600); c.fill(); rgb(c,(.29,.24,.28)); c.set_line_width(4)
    for q in range(7): y=1372+q*q*9+q*24; c.move_to(0,y); c.line_to(2600,y)
    for q in range(-20,40): c.move_to(1300+(q-10)*120,1372); c.line_to(1300+(q-10)*260,H)
    c.stroke(); return grain(s,.17)
def forest():
    s,c=surf(2800,H); c.save(); c.scale(2,1); c.set_source_surface(SP['sky'],0,0); c.paint(); c.restore(); c.arc(660,400,150,0,2*pi); rgb(c,(.40,.47,.62)); c.fill(); c.arc(660,400,108,0,2*pi); rgb(c,(.98,.96,.86)); c.fill(); rgb(c,(.30,.36,.46),.55); c.rectangle(0,700,2800,800); c.fill()
    for x,h,k,n in ((120,900,.24,1),(620,980,.23,2),(1080,860,.25,3),(1540,1000,.23,4),(2080,900,.24,5),(2600,980,.23,6)): tree(c,x,1330,h,(k*.72,k*.86,k*1.15),40+n)
    g=C.LinearGradient(0,1290,0,H); g.add_color_stop_rgb(0,.24,.29,.30); g.add_color_stop_rgb(1,.36,.34,.32); c.set_source(g); c.rectangle(0,1300,2800,700); c.fill()
    for x,h,n in ((330,1500,7),(1290,1560,8),(2330,1500,9)): tree(c,x,1470,h,(.09,.10,.14),60+n)
    for i in range(420): x,y=rng.uniform(0,2800),1310+600*rng.random()**1.3; h=mix(18,60,(y-1310)/600)*rng.uniform(.5,1.2); q=rng.uniform(-12,12); c.move_to(x,y); c.curve_to(x,y-h*.4,x+q*.4,y-h*.7,x+q,y-h); c.set_line_width(4); rgb(c,(.17,.24,.22)); c.stroke()
    for x in (820,1810): c.move_to(x-60,1500); c.curve_to(x-66,1380,x+66,1380,x+60,1500); c.close_path(); fillink(c,(.42,.42,.46),6)
    return grain(s,.15)
# name: painter, width, where the ground is, usable x range, is there open sky, resting light (r,g,b)
SETS=dict(front=(1400,1760,130,1150,1,(.42,.48,.72)),court=(3300,1730,420,2560,0,(.46,.52,.76)),lane=(3000,1690,350,2650,1,(.46,.52,.76)),pit=(1080,1690,330,750,0,(.36,.42,.62)),room=(2200,1700,200,2000,0,(.40,.42,.58)),corridor=(2600,1690,150,2450,0,(.36,.40,.58)),forest=(2800,1700,150,2650,1,(.44,.52,.70)))
def put(c,k,x=0,y=0): c.set_source_surface(SP[k],x,y); c.paint()
def cam(c,x,y,z,w,shake=0,t=0):
    x=cl(x,540/z,w-540/z); y=cl(y,960/z,H-960/z); c.translate(W/2+shake*sin(t*71),H/2+shake*sin(t*83+1)); c.scale(z*(1+shake/500),z*(1+shake/500)); c.translate(-x,-y)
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
def morning():
    s,c=surf(W+400,H); g=C.LinearGradient(0,0,0,1300); [g.add_color_stop_rgb(p,*q) for p,q in ((0,(.46,.66,.86)),(.55,(.93,.80,.68)),(1,(.99,.88,.62)))]; c.set_source(g); c.paint(); g=C.RadialGradient(420,900,60,420,900,640); g.add_color_stop_rgba(0,1,.95,.70,.95); g.add_color_stop_rgba(1,1,.85,.5,0); c.set_source(g); c.paint(); c.arc(420,900,88,0,2*pi); rgb(c,(1,.96,.78)); c.fill()
    for x,y,k in ((300,330,1.2),(1050,240,1),(820,560,.8)):
        for q in range(5): c.save(); c.translate(x+q*62*k,y+18*sin(q*2)); c.scale(1.5,1); c.arc(0,0,(44+14*(q%3))*k,0,2*pi); c.restore(); rgb(c,(1,.96,.92),.75); c.fill()
    return grain(s,.06)
def init():
    SP['sky']=sky(); SP['morning']=morning()
    for k,fn in dict(far=far,lane=lane,front=front,court=court,pit=pit,room=room,corridor=corridor,forest=forest).items(): SP[k]=fn()
    n=cv2.resize(np.random.default_rng(9).random((12,34)).astype(np.float32),(1020,240),interpolation=cv2.INTER_CUBIC); SP['fog']=cv2.GaussianBlur(np.clip((n-.35)*1.7,0,1),(0,0),9)
