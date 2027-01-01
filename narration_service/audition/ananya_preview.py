"""Private full-story Ananya casting. Source, synthesis, and delivery remain separate."""
import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import wave

from .contracts import Sample
from .source import ApprovedStoryReader
from narration_service.backend import check_audio
from mystery.connected_voice_preview import group_text, concatenate
from mystery.narration_timing import trim_edges

GENRES = ("motivation", "lesson", "emotional")
MAX_GROUPS = 16


def select_story(reader, validate):
    """Choose one independently approved, complete one-part morning story."""
    from mystery.story_studio import Hold
    rows = sorted(reader.find("ready"), key=lambda row: row.get("created", 0), reverse=True)
    for genre in GENRES:
        for row in rows:
            if row.get("genre") != genre or len(row.get("parts", [])) != 1:
                continue
            try:
                validate(reader, row["id"], 1, "morning")
                text = " ".join(row["parts"][0]["text"].split())
                groups = group_text([text])
                if not 1 <= len(groups) <= MAX_GROUPS:
                    continue
                for group in groups:
                    Sample(genre, group)
            except (Hold, ValueError):
                continue
            if " ".join(groups) != text:
                raise ValueError("WORD_COVERAGE")
            return {"genre": genre, "text": text, "groups": groups}
    raise ValueError("NO_APPROVED_COMPLETE_STORY")


def source(path):
    from mystery.studio_store import CloudflareD1
    from mystery.studio_preview import ready_script
    db = CloudflareD1(os.environ["CF_ACCOUNT_ID"], os.environ["STUDIO_D1_ID"], os.environ["STUDIO_D1_TOKEN"])
    data = select_story(ApprovedStoryReader(db), ready_script)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as out:
        json.dump(data, out, ensure_ascii=False)
    print("Approved complete morning story selected; no writing or publishing.")


def shorten_zero_gaps(path):
    """Only shorten exact digital silence, not breaths or low-level speech.

    Keep >= .85 s and remove at most .75 s per internal gap. Outer edges
    use the existing conservative trim_edges helper. No gain or tempo edit.
    """
    with wave.open(str(path), "rb") as w:
        params = w.getparams()
        raw = w.readframes(w.getnframes())
    if params.nchannels != 1 or params.sampwidth != 2:
        raise ValueError("PCM_REQUIRED")
    rate = params.framerate
    samples = [x[0] for x in struct.iter_unpack("<h", raw)]
    chunks, cursor, i, removed = [], 0, 0, 0
    while i < len(samples):
        if samples[i] != 0:
            i += 1
            continue
        start = i
        while i < len(samples) and samples[i] == 0:
            i += 1
        if start > 0 and i < len(samples) and i-start >= round(1.25*rate):
            cut = min(i-start-round(.85*rate), round(.75*rate))
            chunks.append(raw[cursor*2:(i-cut)*2])
            cursor = i
            removed += cut
    if removed:
        chunks.append(raw[cursor*2:])
        with wave.open(str(path), "wb") as w:
            w.setparams(params)
            w.writeframes(b"".join(chunks))
    return removed/rate


def generate(backend, manifest, root, revision):
    data = json.loads(manifest.read_text(encoding="utf8"))
    groups = data["groups"]
    if data["genre"] not in GENRES or not 1 <= len(groups) <= MAX_GROUPS or " ".join(groups) != data["text"]:
        raise ValueError("WORD_COVERAGE")
    samples = [Sample(data["genre"], group) for group in groups]
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    raw_paths, refined_paths = [], []
    removed = 0.0
    for index, sample in enumerate(samples):
        raw = root / f"raw-{index:02}.wav"
        refined = root / f"beat-{index:02}.wav"
        backend.synthesize(sample, raw, None)
        check_audio(raw)
        shutil.copyfile(raw, refined)
        removed += trim_edges(refined)
        removed += shorten_zero_gaps(refined)
        check_audio(refined)
        raw_paths.append(raw)
        refined_paths.append(refined)
    # No story shortening: if the full approved narration cannot fit, hold.
    raw_spans = concatenate(raw_paths, root/"original.partial.wav")
    spans = concatenate(refined_paths, root/"connected.partial.wav")
    report = {"model":"Kitten TTS 2 Mini INT8", "revision":revision,
              "voice":"Ananya", "speed":.90, "genre":data["genre"],
              "original_duration_seconds":raw_spans[-1]["end"],
              "duration_seconds":spans[-1]["end"], "seconds_silence_removed":round(removed,3),
              "connected_beats":len(groups), "original_word_count":len(data["text"].split()),
              "beats":[dict(span, text=group, clip=path.name)
                       for span, group, path in zip(spans, groups, refined_paths)]}
    (root/"manifest.json").write_text(json.dumps(report,ensure_ascii=False),encoding="utf8")
    (root/"original.partial.wav").replace(root/"original.wav")
    (root/"connected.partial.wav").replace(root/"connected.wav")
    print("Ananya full-story comparison generated; owner listening required.")


def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("source")
    p.add_argument("path",type=Path)
    p=sub.add_parser("generate")
    p.add_argument("source",type=Path)
    p.add_argument("root",type=Path)
    p.add_argument("model",type=Path)
    args=parser.parse_args()
    try:
        if args.command=="source":
            source(args.path)
        else:
            from contextlib import redirect_stdout,redirect_stderr
            from .providers import KittenAnanya
            for key in ("STUDIO_D1_TOKEN","CF_API_TOKEN","HF_TOKEN","BOT_TOKEN","DADI_VOICE_REFERENCE"):
                os.environ.pop(key,None)
            with open(os.devnull,"w") as quiet,redirect_stdout(quiet),redirect_stderr(quiet):
                generate(KittenAnanya(args.model,"cpu"),args.source,args.root,(args.model/"revision.txt").read_text().strip())
            print("Ananya full story audio ready for private delivery.")
    except Exception as exc:
        print("Ananya preview held:",type(exc).__name__)
        raise SystemExit(1) from None

if __name__=="__main__":
    os.umask(0o077)
    main()
