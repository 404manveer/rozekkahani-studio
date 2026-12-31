"""Conservative, deterministic speech cleanup; never synthesize or change words."""
import argparse
import array
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

FILTER="highpass=f=65,afftdn=nr=6:nf=-42:tn=1:ad=0.5"
MAX_SECONDS=180


def pcm(path):
    with wave.open(str(path),"rb") as w:
        rate=w.getframerate()
        n=w.getnframes()
        if w.getnchannels()!=1 or w.getsampwidth()!=2 or not 8000<=rate<=48000 or not .15<=n/rate<=MAX_SECONDS:
            raise ValueError("unsupported private narration PCM")
        data=array.array("h")
        raw=w.readframes(n)
        if len(raw)!=2*n:
            raise ValueError("incomplete narration PCM")
        data.frombytes(raw)
        if sys.byteorder!="little":
            data.byteswap()
    return rate,data


def rms(values):
    return math.sqrt(sum(v*v for v in values)/max(1,len(values)))


def quiet_tail(samples,rate):
    """Find only sustained low-energy outer tail, not an arbitrary last syllable."""
    block=max(1,round(rate*.02))
    # Compare to a high-energy window, plus a conservative absolute ceiling.
    levels=[rms(samples[i:i+block]) for i in range(0,len(samples),block)]
    peak=max(levels,default=0)
    if peak<100:
        raise ValueError("silent or invalid narration")
    threshold=min(130,peak*.08)
    n=0
    for i in range(len(levels)-1,-1,-1):
        if levels[i]>threshold:
            break
        n+=1
    start=max(0,(len(levels)-n)*block)
    if len(samples)-start<round(.20*rate):
        return None
    return start


def reduce_pause_noise(samples,rate):
    """Smooth, bounded attenuation of quiet regions. Protect nearby syllables."""
    block=max(1,round(rate*.02))
    levels=[rms(samples[i:i+block]) for i in range(0,len(samples),block)]
    gains=[]
    for i in range(len(levels)):
        near=max(levels[max(0,i-4):i+5])
        gains.append(.40+.60*max(0,min(1,(near-110)/240)))
    for i,gain in enumerate(gains):
        end=min(len(samples),(i+1)*block)
        next_gain=gains[min(i+1,len(gains)-1)]
        for j in range(i*block,end):
            g=gain+(next_gain-gain)*(j-i*block)/block
            samples[j]=round(samples[j]*g)


def fade_quiet_tail(samples,rate,reference=None):
    """Keep length and leave a small breath guard; do not suppress loud speech."""
    start=quiet_tail(samples if reference is None else reference,rate)
    if start is None:
        return {"tail_status":"REVIEW_TAIL", "quiet_tail_seconds":0}
    # Preserve first 80 ms of low-level tail; gentle 100 ms fade to digital zero.
    begin=min(len(samples),start+round(.08*rate))
    fade=max(1,round(.10*rate))
    end=min(len(samples),begin+fade)
    for i in range(begin,end):
        samples[i]=round(samples[i]*(1-(i-begin)/max(1,end-begin)))
    for i in range(end,len(samples)):
        samples[i]=0
    return {"tail_status":"QUIET_TAIL_FADED", "quiet_tail_seconds":round((len(samples)-start)/rate,3)}


def write_pcm(path,rate,samples):
    data=array.array("h",samples)
    if sys.byteorder!="little":
        data.byteswap()
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,rate,0,"NONE","not compressed"))
        w.writeframes(data.tobytes())


def clean(source,target):
    source,target=Path(source),Path(target)
    if source.resolve()==target.resolve():
        raise ValueError("do not overwrite original")
    rate,before=pcm(source)
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as d:
        stage=Path(d)/"filtered.wav"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(source),
                        "-af",FILTER,"-ac","1","-ar",str(rate),"-c:a","pcm_s16le",str(stage)],
                       check=True,timeout=90,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        r,after=pcm(stage)
        # FFmpeg filter must not unexpectedly shorten sound or shift the plan.
        if r!=rate or len(after)!=len(before):
            raise ValueError("cleanup changed audio length; original preserved")
        if rms(after)<rms(before)*.50:
            raise ValueError("cleanup attenuated too much; original preserved")
        reduce_pause_noise(after,rate)
        meta=fade_quiet_tail(after,rate,reference=before)
        if rms(after)<rms(before)*.50 or max(abs(v) for v in after)<328:
            raise ValueError("cleanup attenuated too much; original preserved")
        final=Path(d)/"final.wav"
        write_pcm(final,rate,after)
        final.replace(target)
    meta.update(profile="mild-spectral-pause-v2",sample_rate=rate,duration_seconds=round(len(before)/rate,3),
                rms_before=round(rms(before),2),rms_after=round(rms(after),2),
                limitation="Noise reduction is conservative. Tail is faded only when quiet; audible non-speech or unclear last words require listening and targeted review.")
    return meta


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    try:
        print(json.dumps(clean(args.source,args.target)))
    except Exception:
        print("Private audio cleanup held; original preserved.")
        raise SystemExit(1) from None

if __name__=="__main__":
    main()
