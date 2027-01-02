"""Complete private story audition, using the same native Hindi voice and vocoder.
Read-only approved source is prepared by audition.ananya_preview. No new story,
speaker cloning, voice conversion, hosted inference, editorial calls or posting.
"""
import re
from narration_service.audition.ananya_preview import GENRES, MAX_GROUPS
from narration_service.audition.contracts import Sample
from narration_service.audition.directed import plan
from narration_service.kitten_ternary_audition import load_model, synthesize_raw, write_segment
from narration_service.backend import check_audio
from narration_service.kitten_audio_quality import story_gain, check_pcm
from mystery.connected_voice_preview import concatenate
from mystery.narration_timing import trim_edges

TAGS={"natural":"mundane","gentle":"tender","emphasis":"surprised",
      "curious":"contemplative","warm":"tender"}

def direction(data):
    groups=data["groups"]
    genre=data["genre"]
    if genre not in GENRES or not 1<=len(groups)<=MAX_GROUPS or " ".join(groups)!=data["text"]:
        raise ValueError("WORD_COVERAGE")
    for group in groups:
        Sample(genre,group)
        if any(c in group for c in "[]<>()"):
            raise ValueError("INVALID_DIALOGUE_MARKUP")
    # Heuristic native tags guide delivery, not separate speakers or guaranteed emotions.
    return [(TAGS[d.label],g) for d,g in zip(plan(groups),groups)]

# Native emphasis is a direction token, not spoken text. Stay conservative:
# one meaningful cue per connected beat, at most three in the full story.
STRESS_CUES=("आख़िरी","आखिरी","अचानक","तुरंत","सच बताओ","सच्चाई",
             "कभी नहीं","बिल्कुल नहीं","वरना","आख़िरकार","आखिरकार","हैरान",
             "सबसे ज़रूरी","सबसे जरूरी","हिम्मत")
MAX_STRESSES=3
SOFT_GAIN=10**(-.6/20)

def mark_stress(text):
    matches=[]
    for cue in STRESS_CUES:
        for m in re.finditer(r"(?<![\w\u0900-\u097f])"+re.escape(cue)+r"(?![\w\u0900-\u097f])",text):
            matches.append((m.start(),-len(cue),m.end()))
    if not matches:
        return text
    start,_,end=min(matches)
    return text[:start]+"((("+text[start:end]+")))"+text[end:]

def performance(beats):
    """A subtle optional refinement. No altered words, pitch shift, time
    stretch, isolated-word splicing, or artificial claims about exact speed."""
    used=0
    result=[]
    for tag,text in beats:
        marked=text
        gain=1.0
        if tag=="tender":
            # Only attenuate the entire connected tender phrase; never boost
            # or manufacture a word-level gain envelope without alignment.
            gain=SOFT_GAIN
        elif used<MAX_STRESSES:
            marked=mark_stress(text)
            if marked!=text: used+=1
        if marked.replace("(((","").replace(")))","")!=text:
            raise ValueError("WORD_COVERAGE")
        result.append((tag,marked,gain))
    return result

def generate(data,folder,model_path,loader=load_model,render=synthesize_raw,write=write_segment,refine=False):
    beats=direction(data)
    delivery=performance(beats) if refine else [(tag,text,1.0) for tag,text in beats]
    model=loader(folder,model_path)
    raw=[]
    for i,(tag,text,soft) in enumerate(delivery,1):
        (folder/"phase.txt").write_text(f"story_beat_{i}",encoding="ascii")
        wav=render(model,f"[{tag}] {text}",seed=42+i,max_tokens=700)
        # Apply only the small intentional phrase attenuation, prior to the
        # existing one story-wide headroom gain. The baseline remains identical.
        raw.append(wav if soft==1 else [float(v)*soft for v in wav])
    (folder/"phase.txt").write_text("story_headroom",encoding="ascii")
    gain=story_gain(raw)
    paths=[]
    for i,wav in enumerate(raw,1):
        path=folder/f"beat_{i:02d}.wav"
        write(wav,path,gain)
        trim_edges(path)
        check_audio(path)
        paths.append(path)
    (folder/"phase.txt").write_text("story_join",encoding="ascii")
    # Only a complete file is delivered. No scene/shot padding or forced speed.
    tmp=folder/"full_story.partial.wav"
    spans=concatenate(paths,tmp)
    if len(spans)!=len(beats):
        raise ValueError("WORD_COVERAGE")
    check_pcm(tmp)
    tmp.replace(folder/"full_story.wav")
