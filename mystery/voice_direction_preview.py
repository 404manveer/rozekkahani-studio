"""Private voice-direction experiment; no production story, video or publishing."""
import argparse
import base64
import io
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request
import wave

# Separate articulation and emotion exercises; identical words in all candidates.
LINES = ("अरे, ज़रा इधर आओ।", "घबराओ मत, मैं यहीं हूँ।",
         "क्या तुमने सच में देखा?", "जल्दी बताओ, मैं सुन रही हूँ।")
DIRECTION = ((.97, .20), (.91, .33), (.95, .27), (1.04, .0))
TEXT = " ".join(LINES)
MODEL = "gemini-3.8-flash-tts"
STYLES = {
    "F": ("Sulafat", "Native Indian Hindi, warm adult female oral storyteller. Intimate, attentive, conversational rather than announcer-like. Natural short breath groups, gentle reassurance, genuine rising curiosity, a quickening last line. Clear consonants, no exaggerated theatre, no added words or background sound."),
    "G": ("Gacrux", "Native Indian Hindi, mature female oral storyteller. Close and calm, subtly suspenseful, like telling someone a secret. Shift softly from reassurance to curiosity and restrained urgency. Uneven natural pauses, expressive questions; no theatrical whisper, no added words or background sound."),
}


def direction_payload():
    """Text is unchanged, only speed and silence directives vary."""
    return tuple(zip(LINES, DIRECTION))


def audio_from_response(response):
    blocks = [part for step in response.get("steps", []) if step.get("type") == "model_output"
              for part in step.get("content", []) if part.get("type") == "audio" and part.get("data")]
    if not blocks:
        raise ValueError("no audio returned")
    raw = base64.b64decode(blocks[-1]["data"], validate=True)
    if not raw.startswith(b"RIFF") or raw[8:12] != b"WAVE":
        raise ValueError("unknown audio format")
    with wave.open(io.BytesIO(raw), "rb") as w:
        seconds = w.getnframes() / w.getframerate()
        if not 2 <= seconds <= 45:
            raise ValueError("audio duration outside test bounds")
    return raw


def request_body(voice, style):
    return {"model": MODEL,
            "input": [{"type": "user_input", "content": [{"type": "text", "text": TEXT,
                      "annotations": [{"type": "speech_metadata", "style": style}]}]}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice}]}}


def gemini_sample(voice, style, path):
    if os.environ.get("VOICE_FREE_TIER_CONFIRMED") != "yes" or not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError("free account not confirmed")
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/interactions",
          json.dumps(request_body(voice, style)).encode(),
          {"x-goog-api-key": os.environ["GEMINI_API_KEY"], "content-type": "application/json"})
    # One bounded request per candidate. Never retry quota or switch to a paid model.
    with urllib.request.urlopen(req, timeout=65) as response:
        body = json.load(response)
    audio = audio_from_response(body)
    path.write_bytes(audio)


def normalize(path, np, sf):
    a, sr = sf.read(path)
    if sr <= 0 or not np.isfinite(a).all() or not 2 <= len(a) / sr <= 45 or np.max(np.abs(a)) < .01:
        raise ValueError("silent or invalid speech")
    # Same modest peak target; no pitch shifting or artificial breathing.
    sf.write(path, a * min(.8 / np.max(np.abs(a)), 3), sr)


def offline(folder, np, sf):
    sys.path.insert(0, os.environ.get("ENGINE_DIR", str(Path(__file__).resolve().parents[1] / "engine")))
    from pronounce import say
    say(TEXT, str(folder / "D2.wav"), "hf_alpha", .98, strict=True)
    pieces, sr = [], None
    for i, (line, (speed, pause)) in enumerate(direction_payload()):
        tmp = folder / f"clause-{i}.wav"
        say(line, str(tmp), "hf_alpha", speed, strict=True)
        a, rate = sf.read(tmp)
        tmp.unlink()
        if sr is not None and rate != sr:
            raise ValueError("inconsistent sample rate")
        sr = rate
        # Remove only outer generated silence; keep complete consonants and vowels.
        audible = np.flatnonzero(np.abs(a) > .005)
        if not len(audible):
            raise ValueError("silent test phrase")
        a = a[max(0, audible[0] - int(rate * .035)):audible[-1] + 1 + int(rate * .055)]
        pieces.extend([a, np.zeros(round(rate * pause))])
    sf.write(folder / "E.wav", np.concatenate(pieces), sr)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--gemini", action="store_true")
    args = p.parse_args()
    import numpy as np
    import soundfile as sf
    folder = args.folder
    folder.mkdir(parents=True, exist_ok=True)
    offline(folder, np, sf)
    for tag in ("D2", "E"):
        normalize(folder / (tag + ".wav"), np, sf)
    if args.gemini:
        for tag, (voice, style) in STYLES.items():
            path = folder / (tag + ".wav")
            try:
                gemini_sample(voice, style, path)
                normalize(path, np, sf)
                print(f"Candidate {tag}: generated")
            except Exception as exc:
                path.unlink(missing_ok=True)
                # Never print request headers, exception body or response data.
                status = exc.code if isinstance(exc, urllib.error.HTTPError) else type(exc).__name__
                print(f"Candidate {tag}: unavailable ({status})")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
