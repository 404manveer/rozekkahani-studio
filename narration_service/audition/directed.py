"""Ananya connected-phrase performance audition, independent of ASR."""
import argparse
import math
import json
import os
from pathlib import Path
import struct
import traceback
import wave
from dataclasses import dataclass

from .contracts import Sample
from narration_service.speech_primitives import GENRES, MAX_GROUPS
from narration_service.speech_primitives import concatenate, words
from narration_service.backend import check_audio

@dataclass(frozen=True)
class Direction:
    label: str
    speed: float
    gain_db: float
    reason: str

NEUTRAL=Direction("natural",.90,0.0,"ordinary narration")
GENTLE=Direction("gentle",.86,-1.0,"gentle or polite phrasing")
EMPHASIS=Direction("emphasis",.94,1.5,"contrast, urgency or reveal wording")
QUESTION=Direction("curious",.88,.6,"question or opening hook")
WARM=Direction("warm",.87,-.5,"closing payoff")

GENTLE_PHRASES=("धीरे से","प्यार से","कृपया","बेटा","बेटी","मुस्कुराकर","माफ करना","धन्यवाद","हौसला")
EMPHASIS_PHRASES=("अचानक","तभी","लेकिन","मगर","फिर भी","आखिर","आखिरकार","एकदम","तुरंत","सच","हैरान","वरना","रुको")

def sentence_end(text):
    return text.rstrip().rstrip('”"’\'»').rstrip().endswith(("।","?","!","." ,"…"))

def has_phrase(tokens, phrases):
    padded=" "+" ".join(tokens)+" "
    return any(" "+" ".join(words(phrase))+" " in padded for phrase in phrases)

def plan(groups):
    """Use approved connected groups, explicit signals first, story position second.

    Do not insert a rate change mid-thought. Conflicting cues stay neutral.
    This is a heuristic delivery plan, not inferred word timestamps or acting.
    """
    if not groups:
        raise ValueError("NO_CONNECTED_GROUPS")
    result=[]
    for i,text in enumerate(groups):
        if i and not sentence_end(groups[i-1]):
            previous=result[-1]
            result.append(Direction(previous.label,previous.speed,previous.gain_db,"continuation of same connected thought"))
            continue
        tokens=words(text)
        gentle=has_phrase(tokens,GENTLE_PHRASES)
        emphatic=has_phrase(tokens,EMPHASIS_PHRASES)
        if gentle and emphatic:
            direction=NEUTRAL
        elif gentle:
            direction=GENTLE
        elif emphatic:
            direction=EMPHASIS
        elif "?" in text or i==0 and len(groups)>1:
            direction=QUESTION
        elif i==len(groups)-1 and len(groups)>1:
            direction=WARM
        else:
            direction=NEUTRAL
        result.append(direction)
    return result

def gentle_gain(path, db):
    """Bounded fade-in/out gain on whole connected thought, never normalize globally."""
    if not math.isfinite(db) or abs(db)>1.5:
        raise ValueError("UNSAFE_GAIN")
    with wave.open(str(path),"rb") as w:
        params=w.getparams()
        raw=w.readframes(w.getnframes())
    if params.nchannels!=1 or params.sampwidth!=2 or not raw:
        raise ValueError("PCM_REQUIRED")
    values=[v[0] for v in struct.iter_unpack("<h",raw)]
    peak=max(abs(v) for v in values)
    requested=10**(db/20)
    # A loud existing beat needs no boost. No clipping or limiting.
    gain=min(requested,max(1,32700/max(peak,1))) if requested>1 else requested
    if abs(gain-1)<.005:
        return 0.0
    fade=max(1,min(round(.08*params.framerate),len(values)//3))
    for i,value in enumerate(values):
        weight=min(1,i/fade,(len(values)-1-i)/fade)
        weight=.5-.5*math.cos(math.pi*max(0,weight))
        values[i]=round(value*(1+(gain-1)*weight))
    with wave.open(str(path),"wb") as w:
        w.setparams(params)
        w.writeframes(struct.pack("<"+"h"*len(values),*values))
    return round(20*math.log10(gain),2)

