"""Isolated private audio pilot: approved prose, connected speech, advisory ASR."""
import argparse
import json
import os
from pathlib import Path
import unicodedata
import wave

from .independent_narration import LocalSession, split_word_safe, validate_wav
from .narration_timing import trim_edges

GAP = .08
MAX_DURATION = 150
ASR_REVISION = "536b0662742c02347bc0e980a01041f333bce120"


def group_text(lines):
    if not lines or any(not isinstance(x, str) or not x.strip() for x in lines):
        raise ValueError("missing approved narration")
    source = " ".join(" ".join(lines).split())
    groups = split_word_safe(source)
    if " ".join(groups) != source:
        raise ValueError("narration coverage failure")
    return groups


def concatenate(paths, destination):
    spans = []
    frames = 0
    with wave.open(str(destination), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        for index, path in enumerate(paths):
            validate_wav(path.read_bytes())
            with wave.open(str(path), "rb") as w:
                rate = w.getframerate()
                if index == 0:
                    out.setframerate(rate)
                    expected_rate = rate
                elif rate != expected_rate:
                    raise ValueError("inconsistent sample rate")
                if index:
                    gap_frames = round(rate * GAP)
                    out.writeframes(b"\0" * (2 * gap_frames))
                    frames += gap_frames
                start = frames / rate
                frames += w.getnframes()
                if frames / rate > MAX_DURATION:
                    raise ValueError("audio duration exceeds pilot limit")
                out.writeframes(w.readframes(w.getnframes()))
                spans.append({"start": round(start, 3), "end": round(frames/rate, 3)})
    if not spans:
        raise ValueError("empty narration")
    return spans


def words(text):
    # Retain Hindi combining marks/matras; ignore punctuation and formatting.
    text = unicodedata.normalize("NFC", text).casefold()
    return "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in text).split()


def edits(expected, heard):
    a, b = words(expected), words(heard)
    n, m = len(a), len(b)
    if max(n,m) > 1000:
        raise ValueError("ASR transcript too long")
    dp = [[0]*(m+1) for _ in range(n+1)]
    for i in range(n+1): dp[i][0] = i
    for j in range(m+1): dp[0][j] = j
    for i in range(1,n+1):
        for j in range(1,m+1):
            dp[i][j] = min(dp[i-1][j]+1, dp[i][j-1]+1,
                          dp[i-1][j-1]+(a[i-1]!=b[j-1]))
    result = []
    i, j = n, m
    while i or j:
        if i and j and dp[i][j] == dp[i-1][j-1]+(a[i-1]!=b[j-1]):
            if a[i-1] != b[j-1]:
                result.append({"kind":"substitution","expected":a[i-1],"heard":b[j-1]})
            i -= 1; j -= 1
        elif i and dp[i][j] == dp[i-1][j]+1:
            result.append({"kind":"missing","expected":a[i-1]}); i -= 1
        else:
            result.append({"kind":"extra","heard":b[j-1]}); j -= 1
    return list(reversed(result))


def generate(root):
    from .studio_store import connect
    from .studio_preview import select_ready, ready_script
    from .narration_cache import private_cache
    if not os.getenv("STUDIO_D1_ID") or not os.getenv("STUDIO_D1_TOKEN"):
        raise ValueError("private store is required")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    store = connect()
    selected = select_ready(store, "lesson", exact_genre=True)
    if not selected:
        raise ValueError("exactly one approved lesson is required")
    story_id, slot = selected
    script = ready_script(store, story_id, 1, slot)
    lines = [shot["narration"] for shot in script["shots"]]
    groups = group_text(lines)
    os.environ["STUDIO_NARRATION_SCOPE"] = story_id + ":1"
    cache = private_cache()
    paths = []
    with cache.locked():
        session = LocalSession(slot, "lesson", cache)
        session.preflight(groups)
        for i, group in enumerate(groups):
            path = root / f"beat-{i:02}.wav"
            path.write_bytes(session.segment(group))
            trim_edges(path)
            paths.append(path)
        spans = concatenate(paths, root / "connected.partial.wav")
        manifest = {"story_id":story_id,"part":1,"original_shots":len(lines),
                    "connected_beats":len(groups),"duration_seconds":spans[-1]["end"],
                    "new_segments":session.calls,"cache_hits":session.hits,
                    "beats":[dict(span, text=group, clip=path.name)
                             for span, group, path in zip(spans,groups,paths)]}
        (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        (root / "connected.partial.wav").replace(root / "connected.wav")
    print("Private connected audio generated; exact approved text checked.")


def verify(root, model_path):
    from faster_whisper import WhisperModel
    manifest = json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    model = WhisperModel(str(model_path), device="cpu", compute_type="int8",
                         cpu_threads=4, local_files_only=True)
    checks = []
    total, differences = 0, 0
    for beat in manifest["beats"]:
        segments, _ = model.transcribe(str(root/beat["clip"]), language="hi",
             beam_size=3, vad_filter=False, condition_on_previous_text=False)
        heard = " ".join(s.text for s in segments)
        diff = edits(beat["text"], heard)
        count = len(words(beat["text"]))
        total += count; differences += len(diff)
        checks.append({"start":beat["start"],"end":beat["end"],
                       "expected":beat["text"],"recognized":heard,"possible_differences":diff})
    report = {k:v for k,v in manifest.items() if k!="beats"}
    report.update(status="OWNER_LISTENING_REQUIRED", asr_model="Systran/faster-whisper-small",
                  asr_revision=ASR_REVISION, reference_words=total,
                  word_edit_count=differences, indicative_wer=round(differences/max(1,total),3),
                  checks=checks,
                  limitation="ASR can misrecognize Hindi; matches do not prove pronunciation or naturalness. No text is rewritten. Beat times are not word alignment.")
    tmp = root/"report.partial.json"
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(root/"report.json")
    print("Offline Hindi ASR comparison completed; owner review required.")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode", choices=["generate","verify"])
    p.add_argument("root",type=Path)
    p.add_argument("--model",type=Path)
    args=p.parse_args()
    try:
        if args.mode=="generate": generate(args.root)
        else: verify(args.root,args.model)
    except Exception as exc:
        # Never reveal a private script, traceback or raw provider response.
        print("Private audio pilot held: "+type(exc).__name__)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
