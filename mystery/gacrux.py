"""Opt-in, free-tier-only narration for private previews. No production calls."""
import base64
import io
import json
import os
from pathlib import Path
import struct
import urllib.error
import urllib.request
import wave

MODEL = "gemini-3.8-flash-tts"
VOICE = "Gacrux"
STYLE = ("Native Indian Hindi, mature female oral storyteller. Close and calm, "
         "subtly suspenseful, like telling someone a secret. Shift softly from "
         "reassurance to curiosity and restrained urgency. Uneven natural pauses, "
         "expressive questions; no theatrical whisper, no added words or background sound.")
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"


class VoiceUnavailable(RuntimeError):
    """Safe diagnostic: never includes story text, headers or provider output."""


class Session:
    def __init__(self, slot, opener=urllib.request.urlopen):
        if slot not in ("morning", "evening"):
            raise VoiceUnavailable("unknown narration slot")
        self.slot = slot
        self.opener = opener
        self.calls = 0
        self.key = os.environ.get("GEMINI_API_KEY")
        if os.environ.get("VOICE_FREE_TIER_CONFIRMED") != "yes" or not self.key:
            raise VoiceUnavailable("free speech account not confirmed")
        try:
            self.limit = int(os.environ.get("STUDIO_GACRUX_MAX_CALLS") or "16")
        except ValueError:
            raise VoiceUnavailable("invalid request cap") from None
        if not 1 <= self.limit <= 24:
            raise VoiceUnavailable("request cap must be 1–24")

    def preflight(self, texts):
        if not texts or any(not isinstance(t, str) or not t.strip() for t in texts):
            raise VoiceUnavailable("empty narration")
        if len(texts) + self.calls > self.limit:
            raise VoiceUnavailable("episode exceeds free speech request cap")

    def speak(self, text, path):
        self.preflight([text])
        style = STYLE
        if self.slot == "morning":
            style += " For a family story, favor warmth, kindness and wonder; use suspense only where the words justify it."
        body = {"model": MODEL, "input": [{"type": "user_input", "content": [
            {"type": "text", "text": text, "annotations": [
                {"type": "speech_metadata", "style": style}]}]}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": VOICE}]}}
        req = urllib.request.Request(ENDPOINT, json.dumps(body).encode(),
              {"x-goog-api-key": self.key, "content-type": "application/json"})
        self.calls += 1
        try:
            with self.opener(req, timeout=65) as response:
                payload = json.load(response)
            blocks = [p for s in payload.get("steps", []) if s.get("type") == "model_output"
                      for p in s.get("content", []) if p.get("type") == "audio" and p.get("data")]
            if len(blocks) != 1:
                raise ValueError("invalid block count")
            raw = base64.b64decode(blocks[0]["data"], validate=True)
            if not raw.startswith(b"RIFF") or raw[8:12] != b"WAVE":
                raise ValueError("not wav")
            with wave.open(io.BytesIO(raw), "rb") as w:
                if w.getnchannels() != 1 or w.getsampwidth() != 2 or not 8000 <= w.getframerate() <= 48000:
                    raise ValueError("unsupported PCM")
                seconds = w.getnframes() / w.getframerate()
                if not .15 <= seconds <= 45:
                    raise ValueError("invalid length")
                frames = w.readframes(w.getnframes())
                if len(frames) != w.getnframes() * 2 or max(abs(x[0]) for x in struct.iter_unpack("<h", frames)) < 328:
                    raise ValueError("silent or incomplete PCM")
        except Exception as exc:
            status = exc.code if isinstance(exc, urllib.error.HTTPError) else type(exc).__name__
            raise VoiceUnavailable(f"Gacrux unavailable ({status}); preview held without retry or voice substitution") from None
        Path(path).write_bytes(raw)


def prepare_morning(path, session=None):
    """Attach measured external clips after every utterance succeeds."""
    path = Path(path)
    story = json.loads(path.read_text(encoding="utf-8"))
    shots = story["shots"]
    speech = session or Session("morning")
    speech.preflight([s["text"] for s in shots])
    directory = path.parent / "gacrux"
    directory.mkdir(exist_ok=True)
    for i, shot in enumerate(shots):
        audio = directory / f"gacrux-{i:02d}.wav"
        speech.speak(shot["text"], audio)
        shot["audio"] = audio.relative_to(path.parent).as_posix()
    # All voiced shots have audio, and must never fall back to another TTS engine.
    story["tts"] = "none"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(story, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


if __name__ == "__main__":
    import sys
    try:
        prepare_morning(sys.argv[1])
    except VoiceUnavailable as exc:
        sys.exit(str(exc))
