"""Evening ending (owner, 2026-12-25): different from the morning Magical Night card. Red moon, the page picture, "next part, tomorrow 7 PM", follow.
usage: endcard.py story.json workdir profile.png -> workdir/end.mp4"""
import sys, os, json, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from base import *
def F(n): 
    p=next((x for x in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf","/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf") if os.path.exists(x)),None); return ImageFont.truetype(p,n) if p else ImageFont.load_default(n)
def text(lines,h):
    im=Image.new("RGBA",(W,h),(0,0,0,0)); d=ImageDraw.Draw(im); y=0
    for t,n,col in lines: d.text((W//2,y+n//2+10),t,font=F(n),fill=col,anchor="mm",stroke_width=max(2,n//22),stroke_fill=(10,4,8,255)); y+=int(n*1.45)
    return np.array(im)
def over(im,a,y,x=0,k=1.0):
    h,w=a.shape[:2]; y0,y1=max(0,y),min(H,y+h); 
    if y1<=y0 or k<=0: return
    s=a[y0-y:y1-y]; al=s[...,3:]/255*k; im[y0:y1,x:x+w]=(im[y0:y1,x:x+w]*(1-al)+s[...,:3][...,::-1]*al).astype(np.uint8)
def main(story,wd,prof):
    sys.path.insert(0,os.environ["ENGINE_DIR"]); from pipeline import tts; import soundfile as sf
    from scipy.signal import resample_poly,butter,sosfilt
    st=json.load(open(story,encoding="utf-8")); p,of=st["series"]["part"],st["series"]["of"]; last=p>=of
    say="कहानी पूरी हुई। नई डरावनी कहानी, कल शाम सात बजे। फ़ॉलो कर लीजिए।" if last else "आगे क्या हुआ? अगला भाग, कल शाम सात बजे। फ़ॉलो कर लीजिए।"
    v=os.path.join(wd,"end.wav"); tts.kokoro(say,v,voice="hf_alpha",speed=.98,lang="hi"); a,sr=sf.read(v); D=round(1.0+len(a)/sr+.9,2); N=int(D*48000); T=np.arange(N)/48000
    m=np.zeros(N); r=np.random.default_rng(2); w=sosfilt(butter(2,[180,700],"band",fs=48000,output="sos"),r.standard_normal(N)); m+=.10*w/np.abs(w).max()+.05*(np.sin(2*np.pi*55*T)+.7*np.sin(2*np.pi*58.3*T))
    for t in np.arange(.1,D-.4,.95):
        for d in(0,.23): i=int((t+d)*48000); u=np.arange(9600)/48000; n=min(9600,N-i); m[i:i+n]+=.22*(np.sin(2*np.pi*52*u)*np.exp(-u*20))[:n]
    b=resample_poly(a,2,1)
    if not (np.abs(b)>.02).any(): raise SystemExit("the closing voice is empty")
    b=b/np.sqrt(np.mean(b[np.abs(b)>.02]**2))*.155; i=48000; m[:]=m*np.where((T>1)&(T<1+len(b)/48000),.55,1); m[i:i+len(b)]+=b[:N-i]; m*=np.clip(T/.3,0,1)*np.clip((D-T)/.5,0,1); sf.write(os.path.join(wd,"endmix.wav"),np.clip(m,-1,1)*.86,48000)
    s,c=surf(W,H); g=C.LinearGradient(0,0,0,H); [g.add_color_stop_rgb(q,*k) for q,k in((0,(.05,.02,.05)),(.5,(.20,.04,.07)),(1,(.03,.01,.03)))]; c.set_source(g); c.paint()
    g=C.RadialGradient(540,600,120,540,600,760); g.add_color_stop_rgba(0,.85,.16,.12,.75); g.add_color_stop_rgba(1,.5,.05,.08,0); c.set_source(g); c.paint(); c.arc(540,600,335,0,2*pi); rgb(c,(.78,.20,.15)); c.fill()
    for q in((430,480,60),(650,700,82),(690,460,34),(420,740,40)): c.arc(*q,0,2*pi); rgb(c,(.64,.14,.12),.7); c.fill()
    tree(c,40,1980,1560,(.03,.01,.03),51); tree(c,1050,1980,1500,(.03,.01,.03),53); bg=np.frombuffer(grain(s,.10).get_data(),np.uint8).reshape(H,W,4)[...,:3].copy()
    P=Image.open(prof).convert("RGBA").resize((420,420)); mk=Image.new("L",(420,420),0); ImageDraw.Draw(mk).ellipse((3,3,417,417),fill=255); ring=Image.new("RGBA",(460,460),(0,0,0,0)); ImageDraw.Draw(ring).ellipse((4,4,456,456),fill=(240,196,84,255)); P.putalpha(mk); ring.paste(P,(20,20),P); ring=np.array(ring)
    t1=text([("NEW STORY" if last else f"PART {p+1}",118,(255,238,214,255)),("KAL SHAAM 7 BAJE",66,(240,196,84,255))],330); t2=text([("Dadi Ki Kahani",62,(255,244,226,255))],120)
    pill=Image.new("RGBA",(W,170),(0,0,0,0)); d=ImageDraw.Draw(pill); d.rounded_rectangle((300,10,780,150),70,fill=(214,34,40,255),outline=(255,220,180,255),width=5); d.text((540,80),"FOLLOW",font=F(72),fill=(255,255,255,255),anchor="mm"); pill=np.array(pill)
    ff=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","bgr24","-s",f"{W}x{H}","-r","30","-i","-","-i",os.path.join(wd,"endmix.wav"),"-c:v","libx264","-crf","18","-preset","veryfast","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest",os.path.join(wd,"end.mp4")],stdin=subprocess.PIPE)
    for k in range(int(D*30)):
        t=k/30; im=bg.copy(); z=np.zeros((480,270),np.float32)
        for ex,ey,o in((190,1240,.0),(890,1330,.9),(150,1560,1.7)):                       # eyes opening in the dark trees
            if (t+o)%2.6>.16 and t>.5+o*.6: [cv2.circle(z,((ex+q)//4,ey//4),2,1.0,-1,cv2.LINE_AA) for q in(-24,24)]
        z=z+cv2.GaussianBlur(z,(0,0),4)*2.4; im=cv2.add(im,cv2.resize(np.clip(z[...,None]*np.array([60,120,255]),0,255).astype(np.uint8),(W,H)))
        over(im,ring,370+int(8*sin(t*1.8)),310,ez(t,.0,.5)); over(im,t2,850,0,ez(t,.3,.8)); over(im,t1,1010+int(40*(1-ez(t,.6,1.1))),0,ez(t,.6,1.1)); q=1+.035*sin(t*6); b_=cv2.resize(pill,None,fx=q,fy=q,interpolation=cv2.INTER_LINEAR); x=(b_.shape[1]-W)//2
        b_=b_[:,x:x+W] if x>=0 else cv2.copyMakeBorder(b_,0,0,-x,W-b_.shape[1]+x,cv2.BORDER_CONSTANT); over(im,b_[:, :W],1390,0,ez(t,1.2,1.6)); ff.stdin.write(im.tobytes())
    ff.stdin.close(); sys.exit(ff.wait())
if __name__=="__main__": main(*sys.argv[1:4])
