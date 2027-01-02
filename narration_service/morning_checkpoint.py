"""Bounded, private D1 restart checkpoints for the morning preview only.

Manifest-last publication, exact source/code fingerprints, checked byte hashes.
Cache does not certify a picture or speech as publishable.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import time

from narration_service.speech_primitives import validate_wav
from mystery.studio_store import CloudflareD1, connect

TTL = 24 * 3600
CHUNK = 45_000
BATCH = 8
MAX_FILE = 4_400_000
MAX_TOTAL = 48 * 1024 * 1024
MAX_FILES = 25
ROOT = Path(__file__).resolve().parents[1]
CODE = {
    "audio": ("narration_service/character_story_audition.py",
              "narration_service/kitten_ternary_audition.py",
              "narration_service/kitten_ternary_story.py",
              "narration_service/kitten_audio_quality.py",
              "narration_service/mithi_character_audition.py",
              "narration_service/mithi.Dockerfile",
              "mystery/narration_timing.py"),
    "pictures": ("scripts/images.py","director/plan.py","director/lexicon.json"),
}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def key(kind, folder):
    return digest(json.dumps([1,kind,digest((folder/"story.txt").read_bytes()),
                              [digest((ROOT/p).read_bytes()) for p in CODE[kind]]]).encode())

def names_for(kind, folder, out):
    n=len(json.loads((folder/"story.json").read_text(encoding="utf8")))
    if not 8<=n<=18:
        raise ValueError("CHECKPOINT_TURN_COUNT")
    if kind=="audio":
        return folder, [f"turn_{i:02d}.wav" for i in range(1,n+1)]+["timing.json"]
    refs=sorted(p.name for p in out.glob("ref_*.jpg") if re.fullmatch(r"ref_[0-9]+(?:_big)?\.jpg",p.name))
    return out, [f"scene_{i:02d}.jpg" for i in range(1,n+1)]+refs

def check_file(kind,name,raw):
    if not 0<len(raw)<=MAX_FILE:
        raise ValueError("CHECKPOINT_FILE_SIZE")
    if kind=="audio":
        if name=="timing.json":
            if not isinstance(json.loads(raw),dict): raise ValueError("CHECKPOINT_TIMING")
        else:
            validate_wav(raw)
    elif not raw.startswith(b"\xff\xd8") or not raw.endswith(b"\xff\xd9"):
        # Source generator may return PNG bytes saved with a .jpg suffix.
        if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("CHECKPOINT_IMAGE_FORMAT")

class Cache:
    def __init__(self,db,clock=time.time):
        self.db,self.clock=db,clock

    def cleanup(self):
        cutoff=int(self.clock())-TTL
        self.db.batch([("DELETE FROM morning_preview_manifests WHERE created<=?",cutoff),
                       ("DELETE FROM morning_preview_chunks WHERE created<=?",cutoff)])

    def save(self,kind,k,folder,names):
        if not 1<=len(names)<=MAX_FILES or len(set(names))!=len(names):
            raise ValueError("CHECKPOINT_FILE_COUNT")
        data={name:(folder/name).read_bytes() for name in names}
        for name,raw in data.items(): check_file(kind,name,raw)
        files={name:{"size":len(raw),"sha":digest(raw),"chunks":(len(raw)+CHUNK-1)//CHUNK} for name,raw in data.items()}
        self.cleanup()
        old=self.db.run("SELECT generation,body FROM morning_preview_manifests WHERE cache_key=?",k)[0]
        if old and json.loads(old[0]["body"])==files: return
        used=self.db.run("SELECT COALESCE(SUM(LENGTH(data)),0) AS total FROM morning_preview_chunks")[0][0]["total"]
        if int(used)+sum(4*((len(raw)+2)//3)+4*((len(raw)+CHUNK-1)//CHUNK) for raw in data.values())>MAX_TOTAL:
            raise ValueError("CHECKPOINT_STORAGE_CAP")
        gen=secrets.token_hex(16); now=int(self.clock())
        for name,raw in data.items():
            pieces=[raw[i:i+CHUNK] for i in range(0,len(raw),CHUNK)]
            for start in range(0,len(pieces),BATCH):
                self.db.batch([("INSERT INTO morning_preview_chunks VALUES(?,?,?,?,?)",gen,name,j,
                                base64.b64encode(pieces[j]).decode("ascii"),now)
                               for j in range(start,min(start+BATCH,len(pieces)))])
        self.db.run("INSERT OR REPLACE INTO morning_preview_manifests VALUES(?,?,?,?)",k,gen,json.dumps(files),now)
        if old: self.db.run("DELETE FROM morning_preview_chunks WHERE generation=?",old[0]["generation"])

    def restore(self,kind,k,folder,required):
        rows=self.db.run("SELECT generation,body FROM morning_preview_manifests WHERE cache_key=? AND created>?",k,int(self.clock())-TTL)[0]
        if not rows: return False
        row=rows[0]; files=json.loads(row["body"])
        if not 1<=len(files)<=MAX_FILES or not set(required)<=set(files):
            raise ValueError("CHECKPOINT_INCOMPLETE")
        if kind=="audio" and set(required)!=set(files):
            raise ValueError("CHECKPOINT_FILE_NAMES")
        if kind=="pictures" and any(n not in required and not re.fullmatch(r"ref_[0-9]+(?:_big)?\.jpg",n) for n in files):
            raise ValueError("CHECKPOINT_FILE_NAMES")
        result={}
        for name,m in files.items():
            size,count=m["size"],m["chunks"]
            if not 0<size<=MAX_FILE or count!=(size+CHUNK-1)//CHUNK:
                raise ValueError("CHECKPOINT_METADATA")
            parts=[]
            for start in range(0,count,BATCH):
                chunk=self.db.run("SELECT idx,data FROM morning_preview_chunks WHERE generation=? AND name=? AND idx>=? AND idx<? ORDER BY idx",row["generation"],name,start,min(start+BATCH,count))[0]
                if [int(x["idx"]) for x in chunk]!=list(range(start,min(start+BATCH,count))): raise ValueError("CHECKPOINT_INCOMPLETE")
                parts.extend(base64.b64decode(x["data"],validate=True) for x in chunk)
            raw=b"".join(parts)
            if len(raw)!=size or digest(raw)!=m["sha"]: raise ValueError("CHECKPOINT_HASH")
            check_file(kind,name,raw); result[name]=raw
        folder.mkdir(parents=True,exist_ok=True)
        for name,raw in result.items(): (folder/name).write_bytes(raw)
        return True

def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("restore","save"))
    p.add_argument("kind",choices=("audio","pictures"))
    p.add_argument("folder",type=Path); p.add_argument("out",type=Path)
    args=p.parse_args(); os.umask(0o077)
    try:
        if not os.getenv("STUDIO_D1_ID") or not os.getenv("STUDIO_D1_TOKEN") or not os.getenv("CF_ACCOUNT_ID"):
            raise ValueError("CHECKPOINT_D1_UNAVAILABLE")
        cache=Cache(CloudflareD1(os.environ['CF_ACCOUNT_ID'], os.environ['STUDIO_D1_ID'], os.environ['STUDIO_D1_TOKEN']) if args.action=='restore' else connect().db)
        dest,names=names_for(args.kind,args.folder,args.out)
        k=key(args.kind,args.folder)
        if args.action=="restore":
            hit=cache.restore(args.kind,k,dest,names)
            print("hit" if hit else "miss")
        else:
            cache.save(args.kind,k,dest,names); print("saved")
        return 0
    except Exception as exc:
        code=str(exc) if re.fullmatch(r"CHECKPOINT_[A-Z_]+",str(exc)) else type(exc).__name__
        print("Private preview checkpoint held:",code)
        return 1
if __name__=="__main__": raise SystemExit(main())
