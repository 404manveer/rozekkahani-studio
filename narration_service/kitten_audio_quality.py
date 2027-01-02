"""Private Kitten candidate only: preserve unclipped dynamics, do not hide clipping.
Pinned Kitten 0.9.9 HiFTGenerator hard-limits the ISTFT waveform at +/-0.99.
Raise that instance's guard to a bounded raw limit; reject if reached, then
apply one attenuation-only gain before PCM encoding. No production changes.
"""
import math
import wave
import struct

RAW_LIMIT=8.0
TARGET=10**(-3/20)  # -3 dBFS, never boost or compress
RAW_MARGIN=0.01

def allow_unclipped_output(model):
    # Deliberately fail closed if an SDK update changes this exact contract.
    try:
        vocoder=model.codec.s3gen.mel2wav
        limit=float(vocoder.audio_limit)
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("VOCODER_LIMIT_CHANGED") from exc
    if not math.isclose(limit,.99,rel_tol=0,abs_tol=1e-6):
        raise ValueError("VOCODER_LIMIT_CHANGED")
    vocoder.audio_limit=RAW_LIMIT

def check_flat_peaks(values):
    """Detect repeated exact flat rails at the signal's extrema, including
    below-full-scale rails that an ordinary +/-32767 clipping check misses.
    A single rounded peak or one short run does not fail.
    """
    high=max(values); low=min(values)
    peak=max(abs(high),abs(low))
    if peak==0:
        return
    rails={v for v in (high,low) if abs(v)>=.6*peak}
    # Count only consecutive runs at the same signed extreme.
    last=None; length=0; counts={v:0 for v in rails}; runs={v:0 for v in rails}
    for val in values:
        if val==last:
            length+=1
        else:
            if last in rails and length>=3:
                counts[last]+=length; runs[last]+=1
            last=val; length=1
    if last in rails and length>=3:
        counts[last]+=length; runs[last]+=1
    if any(counts[v]>=12 and runs[v]>=2 for v in rails):
        raise ValueError("SATURATED_PEAKS")

def check_raw(wav):
    if len(wav)==0 or any(not math.isfinite(float(v)) for v in wav):
        raise ValueError("INVALID_AUDIO")
    peak=max(abs(float(min(wav))),abs(float(max(wav))))
    if not 0<peak<RAW_LIMIT-RAW_MARGIN:
        raise ValueError("RAW_PEAK_UNSAFE")
    check_flat_peaks(wav)
    return peak

def story_gain(wavs):
    peak=max(check_raw(w) for w in wavs)
    return min(1.0,TARGET/peak)

def check_pcm(path):
    with wave.open(str(path),"rb") as w:
        if w.getsampwidth()!=2 or w.getnchannels()!=1 or w.getframerate()!=24000:
            raise ValueError("INVALID_AUDIO")
        values=[v[0] for v in struct.iter_unpack("<h",w.readframes(w.getnframes()))]
    if not values or max(abs(min(values)),abs(max(values)))>math.ceil(TARGET*32768)+1:
        raise ValueError("PCM_HEADROOM")
    check_flat_peaks(values)
