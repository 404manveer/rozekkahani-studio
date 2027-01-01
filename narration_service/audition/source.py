"""Read-only selection from approved private D1, or an explicit local manifest."""
import json
import os
from pathlib import Path
import re
from .contracts import MAX_CHARS, STYLES, Sample

def paragraphs(text):
    """Return contiguous excerpts at punctuation boundaries, without rewriting."""
    normalized = " ".join(text.split())
    sentences = re.split(r"(?<=[।!?])\s+", normalized)
    chunks, current = [], ""
    for sentence in sentences:
        if len(sentence)>MAX_CHARS:
            if current:
                chunks.append(current)
                current=""
            continue
        joined = " ".join(filter(None,(current,sentence)))
        if len(joined)>MAX_CHARS:
            chunks.append(current)
            current=sentence
        else:
            current=joined
    if current:
        chunks.append(current)
    return chunks

def select_from_store(store, ready_script):
    """Only independently cleared records, no generation, mutation or fallback genre relabeling."""
    from mystery.story_studio import Hold
    from mystery.studio_rules import TYPES
    rows = sorted(store.find("ready"), key=lambda s:s.get("created",0), reverse=True)
    result = {}
    reference = None
    for style in STYLES:
        for row in rows:
            if row.get("genre") != style:
                continue
            try:
                ready_script(store,row["id"],1,TYPES[style]["slot"])
            except Hold:
                continue
            groups = paragraphs(row["parts"][0]["text"])
            usable = [text for text in groups if len(text)>=45]
            if not usable:
                continue
            if reference is None:
                if len(usable)<2:
                    continue
                reference=Sample(style,usable[0])
                result[style]=Sample(style,usable[1])
            else:
                result[style]=Sample(style,usable[0])
            break
    if not reference or not result:
        raise ValueError("NO_APPROVED_PARAGRAPHS")
    return reference, list(result.values())

def write_source(path,reference,samples):
    if reference.text in [s.text for s in samples]:
        raise ValueError("REFERENCE_EQUALS_TARGET")
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x",encoding="utf-8") as f:
        json.dump({"reference":vars(reference),"samples":[vars(s) for s in samples]},f,ensure_ascii=False)

def load_source(path):
    data=json.loads(Path(path).read_text(encoding="utf-8"))
    reference=Sample(**data["reference"])
    samples=[Sample(**s) for s in data["samples"]]
    if not samples or len(samples)>len(STYLES) or len({s.style for s in samples})!=len(samples):
        raise ValueError("INVALID_SAMPLE_SET")
    if reference.text in [s.text for s in samples]:
        raise ValueError("REFERENCE_EQUALS_TARGET")
    return reference,samples

class ApprovedStoryReader:
    """Narrow D1 read adapter; deliberately never constructs Store (which migrates)."""
    def __init__(self, db):
        self.db=db

    @staticmethod
    def _story(row):
        return dict(json.loads(row["data"]),status=row["status"],stage=row["stage"],
                    version=int(row["version"]),seq=int(row["seq"]))

    def find(self,state):
        if state!="ready":
            raise ValueError("APPROVED_ONLY")
        rows,_=self.db.run("SELECT data,status,stage,version,seq FROM stories WHERE status=? ORDER BY created",state)
        return [self._story(row) for row in rows]

    def load(self,story_id):
        rows,_=self.db.run("SELECT data,status,stage,version,seq FROM stories WHERE id=? AND status='ready'",story_id)
        return self._story(rows[0]) if rows else None

def private_source(path):
    if not all(os.getenv(k) for k in ("STUDIO_D1_ID","STUDIO_D1_TOKEN","CF_ACCOUNT_ID")):
        raise ValueError("PRIVATE_STORE_CONFIG")
    from mystery.studio_store import CloudflareD1
    from mystery.studio_preview import ready_script
    db=CloudflareD1(os.environ["CF_ACCOUNT_ID"],os.environ["STUDIO_D1_ID"],os.environ["STUDIO_D1_TOKEN"])
    reference,samples=select_from_store(ApprovedStoryReader(db),ready_script)
    write_source(path,reference,samples)
    print(f"Approved private audition source: {len(samples)} genres; missing {len(STYLES)-len(samples)}")
