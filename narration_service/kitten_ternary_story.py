"""Complete private story audition, using the same native Hindi voice and vocoder.
Read-only approved source is prepared by audition.ananya_preview. No new story,
speaker cloning, voice conversion, hosted inference, editorial calls or posting.
"""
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

def generate(data,folder,model_path,loader=load_model,render=synthesize_raw,write=write_segment):
    beats=direction(data)
    model=loader(folder,model_path)
    raw=[]
    for i,(tag,text) in enumerate(beats,1):
        (folder/"phase.txt").write_text(f"story_beat_{i}",encoding="ascii")
        raw.append(render(model,f"[{tag}] {text}",seed=42+i,max_tokens=700))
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
