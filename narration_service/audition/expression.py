"""Conservative, word-aligned delivery experiment for the approved Ananya A voice."""
import argparse
from difflib import SequenceMatcher
import json
import math
from pathlib import Path
import struct
import traceback
import wave

from mystery.connected_voice_preview import words, concatenate
from narration_service.backend import check_audio

# Explicit lexical cues only; avoid generic negation and arbitrary word stressing.
# A cue is a conservative hint, not a claim that code understands emotion.
RULES = (
    (("अचानक",), "emphasis", 1.8),
    (("तभी",), "emphasis", 1.6),
    (("लेकिन",), "contrast", 1.5),
    (("मगर",), "contrast", 1.5),
    (("आखिरकार",), "reveal", 1.5),
    (("धीरे", "से"), "gentle", -1.3),
    (("प्यार", "से"), "gentle", -1.4),
    (("कृपया",), "polite", -1.4),
    (("बेटा",), "gentle", -1.2),
    (("बेटी",), "gentle", -1.2),
)
MIN_PROBABILITY = .75
MIN_COVERAGE = .85
MAX_CUES = 3


def plan(text, recognized, duration):
    """Only exact, high-confidence ASR word matches can authorize an edit."""
    expected = words(text)
    tokens, timings = [], []
    for item in recognized:
        if not isinstance(item, dict) or not isinstance(item.get("word"), str):
            continue
        normalized = words(item["word"])
        if len(normalized) != 1:
            continue
        # Runtime word dataclasses can contain NumPy scalars or absent
        # timestamps. Keep recognized text for coverage, but never allow
        # an untrusted/malformed timing into a gain edit or JSON report.
        timing = None
        try:
            start,end,prob = (float(item[key]) for key in ("start","end","probability"))
            if all(math.isfinite(v) for v in (start,end,prob)) and 0 <= start < end <= duration and 0 <= prob <= 1:
                timing = {"start": start, "end": end, "probability": prob}
        except (TypeError,ValueError,KeyError,OverflowError):
            pass
        tokens.append(normalized[0])
        timings.append(timing)
    if not expected:
        return []
    matching = SequenceMatcher(None, expected, tokens, autojunk=False)
    aligned = {}
    for block in matching.get_matching_blocks():
        for offset in range(block.size):
            aligned[block.a+offset] = timings[block.b+offset]
    if sum(v is not None for v in aligned.values())/len(expected) < MIN_COVERAGE:
        return []
    cues = []
    for index in range(len(expected)):
        if len(cues) >= MAX_CUES:
            break
        for phrase, label, db in RULES:
            phrase = tuple(words(" ".join(phrase)))
            n = len(phrase)
            if tuple(expected[index:index+n]) != phrase:
                continue
            spans = [aligned.get(j) for j in range(index,index+n)]
            if not all(s and s.get("probability",0) >= MIN_PROBABILITY for s in spans):
                continue
            start,end = spans[0]["start"],spans[-1]["end"]
            if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end <= duration and .11 <= end-start <= 2.5):
                continue
            if any(a["end"] > b["start"]+.02 or b["start"]-a["end"] > .35 for a,b in zip(spans,spans[1:])):
                continue
            # Avoid closely spaced pumping; changes should be separated.
            if cues and start-cues[-1]["end"] < .35:
                continue
            cues.append({"word":" ".join(phrase),"kind":label,"start":start,"end":end,"gain_db":db})
            break
    return cues


def apply_envelopes(source, destination, cues):
    """Preserve PCM timing and pitch, using smooth, bounded local dynamics."""
    with wave.open(str(source),"rb") as w:
        params=w.getparams()
        raw=w.readframes(w.getnframes())
    if params.nchannels!=1 or params.sampwidth!=2:
        raise ValueError("PCM_REQUIRED")
    samples=[x[0] for x in struct.iter_unpack("<h",raw)]
    rate=params.framerate
    edits=[]
    for cue in cues:
        start,end=round(cue["start"]*rate),round(cue["end"]*rate)
        if not 0 <= start < end <= len(samples) or abs(cue["gain_db"]) > 2:
            continue
        peak=max(abs(x) for x in samples[start:end])
        if not peak:
            continue
        requested=10**(cue["gain_db"]/20)
        # No limiter or clipping. Positive gain is reduced if the word is already loud.
        target=min(requested,max(1,32700/peak)) if requested>1 else requested
        if abs(target-1)<.015:
            continue
        fade=max(1,min(round(.045*rate),(end-start)//3))
        for i in range(start,end):
            weight=min(1,(i-start)/fade,(end-1-i)/fade)
            weight=.5-.5*math.cos(math.pi*max(0,weight))
            samples[i]=round(samples[i]*(1+(target-1)*weight))
        edits.append(dict(cue,applied_gain_db=round(20*math.log10(target),2)))
    with wave.open(str(destination),"wb") as w:
        w.setparams(params)
        w.writeframes(struct.pack("<"+"h"*len(samples),*samples))
    return edits


def pcm_for_asr(path):
    """Read validated mono PCM16 WAV directly, bypassing the PyAV file decoder.
    
    Whisper expects a 16 kHz float32 waveform when passed a NumPy array.
    Resampling is for recognition only; the original WAV remains untouched.
    """
    import numpy as np
    from scipy.signal import resample_poly
    with wave.open(str(path),"rb") as w:
        if w.getnchannels()!=1 or w.getsampwidth()!=2 or not 8000<=w.getframerate()<=48000:
            raise ValueError("PCM_REQUIRED")
        rate=w.getframerate()
        frames=w.getnframes()
        raw=w.readframes(frames)
    if not raw or len(raw)!=frames*2:
        raise ValueError("PCM_REQUIRED")
    audio=np.frombuffer(raw,dtype="<i2").astype(np.float32)/np.float32(32768)
    if rate!=16000:
        divisor=math.gcd(rate,16000)
        audio=resample_poly(audio,16000//divisor,rate//divisor)
    audio=np.ascontiguousarray(audio,dtype=np.float32)
    if not audio.size or not np.isfinite(audio).all():
        raise ValueError("PCM_REQUIRED")
    return audio


def create_expression(root, model_path, model_factory=None):
    if model_factory is None:
        from faster_whisper import WhisperModel
        model_factory=WhisperModel
    manifest=json.loads((root/"manifest.json").read_text(encoding="utf8"))
    model=model_factory(str(model_path),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
    paths,report=[],[]
    for index,beat in enumerate(manifest["beats"]):
        original=root/f"raw-{index:02}.wav"
        duration=check_audio(original)
        segments,_=model.transcribe(pcm_for_asr(original),language="hi",beam_size=3,
            vad_filter=False,condition_on_previous_text=False,word_timestamps=True)
        recognized=[{"word":getattr(w,"word",None),"start":getattr(w,"start",None),
                     "end":getattr(w,"end",None),"probability":getattr(w,"probability",None)}
                    for segment in segments for w in (getattr(segment,"words",None) or [])]
        cues=plan(beat["text"],recognized,duration)
        destination=root/f"expressive-{index:02}.wav"
        edits=apply_envelopes(original,destination,cues)
        if abs(check_audio(destination)-duration)>.001:
            raise ValueError("TIMING_CHANGED")
        paths.append(destination)
        report.append({"beat":index,"text":beat["text"],"edits":edits})
    count=sum(len(beat["edits"]) for beat in report)
    if not count:
        raise ValueError("NO_RELIABLY_ALIGNED_CUES")
    spans=concatenate(paths,root/"expressive.partial.wav")
    # This is a dynamics experiment only, deliberately not simulated pitch/emotion.
    result={"voice":"Ananya","speed":.90,"model_revision":manifest["revision"],"edits":count,
            "duration_seconds":spans[-1]["end"],"beats":report,
            "limitation":"Conservative word-aligned gain changes are not true emotional acting, and ASR alignment is fallible. No pitch, time or script change."}
    (root/"expression-report.json").write_text(json.dumps(result,ensure_ascii=False),encoding="utf8")
    (root/"expressive.partial.wav").replace(root/"expressive.wav")
    print(f"Expression candidate ready: {count} aligned local dynamics edits; owner listening required.")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("model",type=Path)
    args=parser.parse_args()
    try:
        create_expression(args.root,args.model)
    except Exception as exc:
        # Only code locations, not exception messages, source text, paths
        # or locals, can appear in this public Actions diagnostic.
        frames=traceback.extract_tb(exc.__traceback__)
        locations=" > ".join(f"{Path(f.filename).name}:{f.lineno}:{f.name}" for f in frames[-4:])
        reason=str(exc) if type(exc) is ValueError and str(exc) in {
            "NO_RELIABLY_ALIGNED_CUES","TIMING_CHANGED","PCM_REQUIRED"} else type(exc).__name__
        print("Private expression audition held:",reason,"at",locations)
        raise SystemExit(1) from None
