"""Private morning adapter: explicit cast and shots, exact speech, measured WAVs.

No story generation or review, no production publishing and no fallback voice.
The approved legacy renderer receives one pre-generated audio clip per shot.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil

from narration_service.character_story_audition import validate_turns, CAST, ALTERNATE_B
from narration_service.speech_primitives import validate_wav
from mystery.narration_timing import total_seconds

STYLE = "Warm Indian 2D cartoon storybook, clean silhouettes, soft morning light, portrait 9:16"

def line(value, maximum):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum or any(ord(c)<32 for c in value):
        raise ValueError("MORNING_DIALOGUE_FIELD")
    return value

def decode_private_json(raw):
    """Normalize known mobile copy wrappers only; never repair or replace story words."""
    if not isinstance(raw,str) or not raw.strip() or len(raw)>24000:
        raise ValueError("MORNING_DIALOGUE_SOURCE")
    value=raw.strip().lstrip("\ufeff").strip()
    lines=value.splitlines()
    if len(lines)>=2 and lines[0].strip().lower() in ("```json","```") and lines[-1].strip()=="```":
        value="\n".join(lines[1:-1]).strip()
    try:
        data=json.loads(value)
        if isinstance(data,str):
            data=json.loads(data)
    except json.JSONDecodeError as exc:
        raise ValueError(f"MORNING_DIALOGUE_JSON_LINE_{exc.lineno}_COLUMN_{exc.colno}") from None
    if not isinstance(data,dict):
        raise ValueError("MORNING_DIALOGUE_SCHEMA")
    return data

def prepare(raw, folder):
    data=decode_private_json(raw)
    if set(data)!={"title","genre","caption","cast","turns"} or data["genre"] not in {"lesson","motivation","emotional"}:
        raise ValueError("MORNING_DIALOGUE_SCHEMA")
    title=line(data["title"],100); caption=line(data["caption"],160)
    cast=data["cast"]
    if set(cast)!={"a","b"}:
        raise ValueError("MORNING_DIALOGUE_CAST")
    for c in cast.values():
        if set(c)!={"name","description"} or not re.fullmatch(r"[A-Za-z]{2,25}", c["name"]) or len(line(c["description"],180))<28:
            raise ValueError("MORNING_DIALOGUE_CAST")
    if cast["a"]["name"]==cast["b"]["name"]:
        raise ValueError("MORNING_DIALOGUE_CAST")
    rows=data["turns"]
    if not isinstance(rows,list) or not 8<=len(rows)<=18:
        raise ValueError("MORNING_DIALOGUE_TURNS")
    turns=[]; visuals=[]
    for r in rows:
        if set(r)!={"who","mood","text","cast","visual"}:
            raise ValueError("MORNING_DIALOGUE_TURN")
        present=r["cast"]
        if (not isinstance(present,list) or not present or len(present)!=len(set(present))
                or any(x not in cast for x in present) or (r["who"]!="narrator" and r["who"] not in present)):
            raise ValueError("MORNING_DIALOGUE_VISIBLE_SPEAKER")
        turns.append({k:r[k] for k in ("who","mood","text")})
        prompt=line(r["visual"],500)
        prompt += ". " + "; ".join(cast[x]["name"]+": "+cast[x]["description"] for x in present)
        prompt += ". "+STYLE+". Keep heads and hands within safe frame; anatomically correct limbs, no extra people, no text, no letters, no logos or watermarks."
        visuals.append((present,prompt))
    validate_turns(turns)
    blocks=[f"TITLE: {title}",f"HOOK: {turns[0]['text']}","HOOK_IN_NARRATION: yes","CHARACTERS:"]
    blocks += [f"{c['name']}: {c['description']}" for c in cast.values()]
    blocks += [f"STYLE: {STYLE}","CONTINUITY:",""]
    for i,(turn,(present,prompt)) in enumerate(zip(turns,visuals),1):
        blocks += [f"SHOT {i}",f"Narration: {turn['text']}",f"Shot cast: {', '.join(cast[x]['name'] for x in present)}",f"Image prompt: {prompt}",""]
    blocks += [f"CAPTION: {caption}"]
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"story.txt").write_text("\n".join(blocks),encoding="utf8")
    (folder/"story.json").write_text(json.dumps(turns,ensure_ascii=False),encoding="utf8")
    seo={"title":title,"genre":data["genre"],"caption":caption,"series":{"part":1,"of":1},
         "shots":[{"narration":t["text"]} for t in turns]}
    (folder/"seo-source.json").write_text(json.dumps(seo,ensure_ascii=False),encoding="utf8")
    (folder/"b-only.json").write_text(json.dumps({str(i):t["text"] for i,t in enumerate(turns) if t["who"]=="b"},ensure_ascii=False),encoding="utf8")
    return turns

def attach(folder, out):
    turns=json.loads((folder/"story.json").read_text(encoding="utf8"))
    validate_turns(turns)
    timing=json.loads((folder/"timing.json").read_text(encoding="utf8"))
    if timing["voices"]!=dict(CAST,b=ALTERNATE_B) or len(timing["turns"])!=len(turns):
        raise ValueError("MORNING_DIALOGUE_VOICE_COVERAGE")
    paths=[]; lengths=[]
    for i,(turn,span) in enumerate(zip(turns,timing["turns"]),1):
        if span["who"]!=turn["who"] or span["mood"]!=turn["mood"]:
            raise ValueError("MORNING_DIALOGUE_TIMELINE")
        p=folder/f"turn_{i:02d}.wav"
        length=validate_wav(p.read_bytes())
        if abs(length-(span["end"]-span["start"]))>.005:
            raise ValueError("MORNING_DIALOGUE_AUDIO_LENGTH")
        paths.append(p); lengths.append(length)
    if total_seconds(lengths)>90:
        raise ValueError("MORNING_DIALOGUE_DURATION")
    seo=json.loads((folder/"seo-source.json").read_text(encoding="utf8"))
    if [s["narration"] for s in seo["shots"]]!=[t["text"] for t in turns]:
        raise ValueError("MORNING_DIALOGUE_TEXT_COVERAGE")
    out.mkdir(parents=True,exist_ok=True)
    audio=out/"dialogue"; audio.mkdir(exist_ok=True)
    shots=[]
    for i,(turn,p) in enumerate(zip(turns,paths),1):
        dest=audio/p.name
        shutil.copyfile(p,dest)
        shots.append(dict(image=f"scene_{i:02d}.jpg",audio=f"dialogue/{p.name}",text=turn["text"],speaker=turn["who"],mood=turn["mood"]))
    story=dict(title=seo["title"],tts="none",lang="hi",speed=1.0,max_seconds=90,fps=30,
               transitions="auto",preview_quality="tight-v1",motion_style="anchored-v1",shots=shots)
    (out/"story.json").write_text(json.dumps(story,ensure_ascii=False),encoding="utf8")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("source","attach")); p.add_argument("folder",type=Path)
    p.add_argument("--out",type=Path,default=Path("out"))
    a=p.parse_args(); os.umask(0o077)
    try:
        if a.stage=="source": prepare(os.environ.pop("STUDIO_MORNING_DIALOGUE",""),a.folder)
        else: attach(a.folder,a.out)
    except Exception as exc:
        code=str(exc) if re.fullmatch(r"MORNING_DIALOGUE_[A-Z_0-9]+",str(exc)) else type(exc).__name__
        a.folder.mkdir(parents=True,exist_ok=True)
        (a.folder/"status.txt").write_text(code, encoding="ascii")
        print("Private morning dialogue held:",code)
        return 1
    print("Private morning dialogue:",a.stage,"complete.")
    return 0
if __name__=="__main__": raise SystemExit(main())
