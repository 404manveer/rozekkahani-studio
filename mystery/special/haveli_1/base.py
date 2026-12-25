"""Puppet engine: helpers shared with the approved Raghu proof."""
import cairocffi as C, numpy as np, cv2, math
W,H,FPS=1080,1920,30; INK=(.09,.07,.12); sin,cos,pi=math.sin,math.cos,math.pi
def cl(x,a=0,b=1): return max(a,min(b,x))
def ez(t,a,b): u=cl((t-a)/(b-a)); return u*u*(3-2*u)
def mix(a,b,u): return a+(b-a)*u
def surf(w,h): s=C.ImageSurface(C.FORMAT_ARGB32,w,h); return s,C.Context(s)
def rgb(c,col,a=1): c.set_source_rgba(*col,a)
def limb(c,pts,w,col,ink=6):
    c.set_line_cap(C.LINE_CAP_ROUND); c.set_line_join(C.LINE_JOIN_ROUND)
    for ww,cc in ((w+ink,INK),(w,col)):
        c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:]]; c.set_line_width(ww); rgb(c,cc); c.stroke()
def fillink(c,col,ink=6):
    rgb(c,col); c.fill_preserve(); rgb(c,INK); c.set_line_width(ink); c.set_line_join(C.LINE_JOIN_ROUND); c.stroke()
def ik(h,a,l1,l2):
    dx,dy=a[0]-h[0],a[1]-h[1]; d=min(math.hypot(dx,dy),l1+l2-.5); base=math.atan2(dy,dx)
    k=math.acos(cl((l1*l1+d*d-l2*l2)/(2*l1*d),-1,1)); return (h[0]+l1*cos(base-k),h[1]+l1*sin(base-k))
rng=np.random.default_rng(4)
def grain(s,k=.10):
    b=np.frombuffer(s.get_data(),np.uint8).reshape(s.get_height(),s.get_width(),4); h,w=b.shape[:2]
    n=sum(cv2.resize(rng.random((max(2,h//d),max(2,w//(d*3)))).astype(np.float32),(w,h),interpolation=cv2.INTER_CUBIC)*q for d,q in ((90,.5),(24,.3),(6,.2)))
    g=(1+k*2*(n-.5))[...,None]; b[...,:3]=np.minimum(np.clip(b[...,:3]*g,0,255),b[...,3:4]).astype(np.uint8); s.mark_dirty(); return s
def tree(c,x,y,h,col,seed):
    r=np.random.default_rng(seed)
    def br(x,y,a,l,w,d):
        X,Y=x+l*cos(a),y+l*sin(a); c.move_to(x,y); c.curve_to(x+l*.4*cos(a+.25),y+l*.4*sin(a+.25),X-l*.3*cos(a-.2),Y-l*.3*sin(a-.2),X,Y); c.set_line_width(w); c.set_line_cap(C.LINE_CAP_ROUND); rgb(c,col); c.stroke()
        if d: [br(X,Y,a+q+r.uniform(-.2,.2),l*r.uniform(.62,.8),w*.6,d-1) for q in (-.55,.1,.6)]
    br(x,y,-pi/2+r.uniform(-.12,.12),h*.34,h*.055,5)
def sky():
    s,c=surf(W+400,H); g=C.LinearGradient(0,0,0,1300); [g.add_color_stop_rgb(p,*q) for p,q in ((0,(.10,.13,.27)),(.55,(.24,.31,.50)),(1,(.52,.56,.66)))]; c.set_source(g); c.paint()
    for _ in range(170): c.arc(rng.uniform(0,W+400),rng.uniform(0,900),rng.uniform(1,3),0,2*pi); rgb(c,(1,1,.9),rng.uniform(.3,.9)); c.fill()
    g=C.RadialGradient(330,400,60,330,400,520); g.add_color_stop_rgba(0,.95,.95,.85,.6); g.add_color_stop_rgba(1,.8,.85,1,0); c.set_source(g); c.paint(); c.arc(330,400,108,0,2*pi); rgb(c,(.98,.96,.86)); c.fill()
    for q in ((290,370,24),(360,430,17),(338,352,11)): c.arc(*q,0,2*pi); rgb(c,(.88,.86,.76)); c.fill()
    return grain(s,.07)
def far():
    s,c=surf(2400,H); rgb(c,(.27,.32,.45)); c.move_to(0,1180); [c.line_to(x,1130-60*sin(x/210)-30*sin(x/83)) for x in range(0,2420,20)]; c.line_to(2400,H); c.line_to(0,H); c.fill()
    X,Y=1500,1200; k=(.18,.20,.31); rgb(c,k); c.rectangle(X,Y-420,560,460); c.fill()                       # haveli
    for q in (0,240,480): c.rectangle(X+q-10,Y-520,100,140); c.fill(); c.arc(X+q+40,Y-520,50,pi,2*pi); c.fill(); c.rectangle(X+q+36,Y-610,8,50); c.fill()
    for i in range(4):
        for j in range(2): xx,yy=X+50+i*130,Y-350+j*170; c.rectangle(xx,yy,54,80); c.arc(xx+27,yy,27,pi,2*pi); rgb(c,(1,.74,.30) if (i,j)==(2,0) else (.10,.11,.19)); c.fill()
    [tree(c,x,1220,h,(.15,.17,.27),n) for n,(x,h) in enumerate(((180,700),(760,560),(1180,640),(2260,760)))]; return grain(s,.08)
def lane():
    s,c=surf(3000,H); g=C.LinearGradient(0,1180,0,H); g.add_color_stop_rgb(0,.44,.42,.44); g.add_color_stop_rgb(1,.62,.52,.42); c.set_source(g); c.rectangle(0,1210,3000,H); c.fill()
    for x0,w,h,col in ((60,430,330,(.56,.42,.35)),(620,360,270,(.48,.42,.40)),(1420,460,350,(.58,.44,.34)),(2150,380,300,(.50,.40,.38))):   # mud huts
        c.rectangle(x0,1230-h*.62,w,h*.62); fillink(c,col,5); c.move_to(x0-46,1230-h*.6); c.line_to(x0+w*.5,1230-h*1.12); c.line_to(x0+w+46,1230-h*.6); c.close_path(); fillink(c,(.36,.28,.22),5)
        rgb(c,(.26,.20,.17)); c.set_line_width(4)
        for q in range(9): c.move_to(x0+w*.5,1230-h*1.1); c.line_to(x0-40+q*(w+80)/8,1230-h*.61); c.stroke()
        c.rectangle(x0+w*.38,1230-h*.44,w*.22,h*.44); fillink(c,(.17,.13,.13),5)
    for i in range(260): x,y=rng.uniform(0,3000),1230+690*rng.random()**1.3; r=mix(2,13,(y-1230)/690)*rng.uniform(.5,1.2); c.save(); c.translate(x,y); c.scale(1.6,.6); c.arc(0,0,r,0,2*pi); c.restore(); rgb(c,(.40,.33,.29)); c.fill()
    rgb(c,(.44,.36,.31),.6); c.set_line_width(12)
    for y in (1500,1620): c.move_to(0,y); [c.line_to(x,y+8*sin(x/170)+5*sin(x/61)) for x in range(0,3000,30)]; c.stroke()
    for x in range(30,3000,34):
        if sin(x/240)>-.25:
            for q in range(5): c.move_to(x+q*8,1262); c.curve_to(x+q*8,1235,x+q*8+rng.uniform(-14,14),1215,x+q*8+rng.uniform(-20,20),1262-rng.uniform(40,95)); c.set_line_width(5); rgb(c,(.27,.33,.27)); c.stroke()
    return grain(s,.13)
