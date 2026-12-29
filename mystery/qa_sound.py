"""Is every spoken line really audible in the FINISHED film?   exit 0 yes, 1 no
    evening reel : qa_sound.py film.mp4 WORKDIR [story.json]
    morning reel : qa_sound.py --morning film.mp4 OUTDIR      (a failure is also written to OUTDIR/stop.txt, so it cannot post itself)

Loudness and silence say nothing about the voice: wind, crickets and heartbeats hide a missing one (found 29 Dec 2026: a film without
any voice passed). So every voice clip of WORKDIR/timeline.json is looked for at its place in the film: the same sound wave must be there."""
import json, os, subprocess, sys
import numpy as np

SR = 16000
HEARD = .4           # likeness of the wave, 0 to 1. Measured on four real parts: spoken lines 0.82 to 0.99, missing lines 0.04 to 0.06
LOW, HIGH = 250, 3800                                              # where speech lives; keeps wind, drums and hiss out


def sound_of(path):
    "the first sound track as mono numbers at SR; empty when there is none"
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    x = np.frombuffer(r.stdout[:len(r.stdout) // 4 * 4], np.float32).astype(float)
    return np.where(np.isfinite(x), x, 0)


def clip(path):
    x = sound_of(path)
    if not len(x): raise ValueError("no sound in " + os.path.basename(path))
    return x


def speech_band(x):
    f = np.fft.rfft(x, len(x)); hz = np.fft.rfftfreq(len(x), 1 / SR); f[(hz < LOW) | (hz > HIGH)] = 0
    return np.fft.irfft(f, len(x))


def likeness(sound, voice, at, slack=.15):
    "best normalised correlation of the voice with the film around `at` seconds"
    n = len(voice); a = max(0, int((at - slack) * SR)); part = sound[a:int((at + slack) * SR) + n]
    if n < SR // 10 or len(part) < n: part = np.pad(part, (0, max(0, n - len(part))))
    v = speech_band(voice); p = speech_band(part); m = 1 << int(np.ceil(np.log2(len(p) + n)))
    c = np.fft.irfft(np.fft.rfft(p, m) * np.conj(np.fft.rfft(v, m)), m)[:len(p) - n + 1]; e = np.cumsum(np.concatenate([[0], p ** 2])); e = e[n:] - e[:-n]
    return float(np.max(c / np.sqrt(np.maximum(e, 1e-9) * max(np.sum(v ** 2), 1e-9)))) if np.sum(v ** 2) > 1e-6 else 0.0


def speaking(voice):
    "seconds in which the clip really has sound"
    k = SR // 50; lev = np.sqrt((voice[:len(voice) // k * k].reshape(-1, k) ** 2).mean(1)) if len(voice) >= k else np.zeros(1)
    return float((lev > .01).sum()) / 50


def one_line(sound, path, at, words, name, slack=.15):
    "-> (problem or None, likeness or None)"
    try: v = clip(path)
    except Exception: return f"the voice file of {name} cannot be read", None
    talk = speaking(v)
    if talk < max(.15, .11 * words): return f"the voice of {name} is silent or cut off ({talk:.1f}s for {words} words)", None
    k = likeness(sound, v, at, slack)
    return (f"the voice of {name} cannot be heard in the film" if k < HEARD else None), round(k, 2)


def empty(sound): return len(sound) < SR or np.abs(sound).max() < .005


def check(film, work, story=None):
    "the evening reel -> (problems, [(shot, likeness)])"
    tl = json.load(open(os.path.join(work, "timeline.json"), encoding="utf-8")); sound = sound_of(film); F, got = [], []
    lines = {s["n"]: s for s in (story or {}).get("shots", [])}
    if empty(sound): return ["the sound track is empty"], []
    for s in tl:
        said = [v.get("text", "") for v in lines.get(s["n"], {}).get("voices", []) if isinstance(v, dict)]
        if not s.get("clips"): F.append(f"shot {s['n']} has no voice"); continue
        for i, c in enumerate(s["clips"]):
            why, k = one_line(sound, os.path.join(work, c["f"]), c["t"], len(said[i].split()) if i < len(said) else 0, f"shot {s['n']}")
            if why: F.append(why)
            if k is not None: got.append((s["n"], k))
    end = os.path.join(work, "end.wav")
    if os.path.exists(end):                                             # the closing line; its place depends on the length of the story
        why, k = one_line(sound, end, tl[-1]["t1"] + 5, 0, "the closing line", 6.5)
        if why: F.append(why)
        if k is not None: got.append(("end", k))
    return F, got


def check_morning(film, out):
    """the morning reel -> (problems, [(shot, likeness)]).  OUT/final.mp4.voices.json is written by the engine (make.py);
    the closing line is out/outro_work/render/assets/closing.wav, placed by out/outro.json"""
    lines = json.load(open(os.path.join(out, "final.mp4.voices.json"), encoding="utf-8")); sound = sound_of(film); F, got = [], []
    if empty(sound): return ["the sound track is empty"], []
    if not lines: return ["the story has no voice"], []
    for x in lines:
        name = f"shot {x['shot'] + 1}"
        if not x.get("file"): F.append(f"{name} has no voice"); continue
        why, k = one_line(sound, x["file"], x["start"], x.get("words", 0), name)
        if why: F.append(why)
        if k is not None: got.append((x["shot"] + 1, k))
    card = os.path.join(out, "outro.json")
    if os.path.exists(card):
        m = json.load(open(card, encoding="utf-8")); at = len(sound) / SR - m["card_s"] + m["voice_start"]
        why, k = one_line(sound, os.path.join(out, "outro_work", "render", "assets", "closing.wav"), at, 0, "the closing line", .6)
        if why: F.append(why)
        if k is not None: got.append(("end", k))
    return F, got


if __name__ == "__main__":
    if sys.argv[1] == "--morning":
        film, out = sys.argv[2:4]
        try: F, got = check_morning(film, out)
        except Exception as e: F, got = [f"the voice could not be checked ({type(e).__name__})"], []
        if F:
            with open(os.path.join(out, "stop.txt"), "a", encoding="utf-8") as f: f.write("Voice: " + "; ".join(F[:4]) + "\n")
    else:
        st = json.load(open(sys.argv[3], encoding="utf-8")) if len(sys.argv) > 3 else None
        F, got = check(sys.argv[1], sys.argv[2], st)
    print("PASS" if not F else "FAIL: " + "; ".join(F)); print("likeness", got); sys.exit(bool(F))
