"""Private preview timing: no artificial delay at each image change."""
import io
import math
import struct
import wave
from pathlib import Path

PROFILE = "tight-v1"
LEAD_FIRST, LEAD, TAIL, TR = .20, .08, .22, .12

def span_seconds(length, first=False):
    if not math.isfinite(length) or length <= 0:
        raise ValueError("invalid speech duration")
    return (LEAD_FIRST if first else LEAD) + length + TAIL

def total_seconds(lengths):
    return sum(span_seconds(x,i==0) for i,x in enumerate(lengths))-TR*max(0,len(lengths)-1)

def trim_edges(path):
    """Trim only long, near-silent outer edges, not internal expressive pauses.
    Keep 100 ms around the first/last audible sample and limit removal to .75s/edge.
    The raw D1 checkpoint is untouched; only the private render copy is edited.
    """
    p=Path(path); raw=p.read_bytes()
    with wave.open(io.BytesIO(raw),"rb") as src:
        rate=src.getframerate()
        if src.getnchannels()!=1 or src.getsampwidth()!=2:
            raise ValueError("expected mono PCM16")
        frames=src.readframes(src.getnframes())
        params=src.getparams()
    values=[v[0] for v in struct.iter_unpack("<h",frames)]
    if not values: raise ValueError("empty audio")
    # Very conservative absolute threshold: only near silence.
    audible=[i for i,x in enumerate(values) if abs(x)>32]
    if not audible: raise ValueError("silent audio")
    start=min(round(rate*.75),max(0,audible[0]-round(rate*.10)))
    end=max(len(values)-round(rate*.75),min(len(values),audible[-1]+1+round(rate*.10)))
    if start==0 and end==len(values): return 0
    out=io.BytesIO()
    with wave.open(out,"wb") as w:
        w.setparams(params); w.writeframes(frames[start*2:end*2])
    p.write_bytes(out.getvalue())
    return (start+len(values)-end)/rate

def safe_keys(w,h,t0,t1):
    """Fit the original plate in the portrait, no compounded perspective or zoom."""
    if w<=0 or h<=0 or t1<=t0: raise ValueError("invalid shot geometry")
    k=dict(fx=w/2,fy=h/2,S=min(1080/w,1920/h))
    return [dict(k,t=t0),dict(k,t=t1)]
