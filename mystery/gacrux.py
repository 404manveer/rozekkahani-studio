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
from contextlib import contextmanager, ExitStack
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import time

MODEL = "gemini-3.8-flash-tts"
VOICE = "Gacrux"
STYLE = ("Native Indian Hindi, mature female oral storyteller. Close and calm, "
         "subtly suspenseful, like telling someone a secret. Shift softly from "
         "reassurance to curiosity and restrained urgency. Uneven natural pauses, "
         "expressive questions; no theatrical whisper, no added words or background sound.")
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"


class VoiceUnavailable(RuntimeError):
    """Safe diagnostic: never includes story text, headers or provider output."""


def style_for(slot):
    return STYLE + (" For a family story, favor warmth, kindness and wonder; use suspense only where the words justify it." if slot == "morning" else "")


def validate_wav(raw):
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
        return seconds


def retry_delay(header, now=None):
    now = time.time() if now is None else now
    try:
        wait = int(header)
    except (TypeError, ValueError):
        try:
            wait = parsedate_to_datetime(header).timestamp() - now
        except (TypeError, ValueError, OverflowError, AttributeError):
            wait = 0
    return max(3600, min(7*86400, int(wait)))


def safe_cache_error(exc):
    from .narration_cache import CacheHold
    if isinstance(exc, CacheHold):
        msg = str(exc.args[0])
        if len(exc.args) == 2:
            msg += "; eligible after " + datetime.fromtimestamp(exc.args[1], timezone.utc).isoformat()
        return VoiceUnavailable(msg)
    return VoiceUnavailable("private narration checkpoint unavailable; no further requests")


@contextmanager
def private_session(slot):
    from .narration_cache import private_cache
    with ExitStack() as stack:
        try:
            cache = private_cache()
            stack.enter_context(cache.locked())
        except Exception as exc:
            raise safe_cache_error(exc) from None
        yield Session(slot, cache=cache)


def report_failure(exc):
    # Only our fixed diagnostic messages, no provider bodies or private words.
    message = str(exc)
    if os.getenv("STUDIO_NARRATION_STATUS"):
        Path(os.environ["STUDIO_NARRATION_STATUS"]).write_text(message, encoding="utf-8")
    return message


class Session:
    def __init__(self, slot, opener=urllib.request.urlopen, cache=None):
        if slot not in ("morning", "evening"):
            raise VoiceUnavailable("unknown narration slot")
        self.slot = slot
        self.cache = cache
        self.hits = 0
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
        missing = len(texts)
        if self.cache:
            try:
                missing = sum(not self.cache.has(key) for key in {self.cache_key(t) for t in texts})
            except Exception as exc:
                raise safe_cache_error(exc) from None
        if missing + self.calls > self.limit:
            raise VoiceUnavailable("episode exceeds free speech request cap")

    def cache_key(self, text):
        return self.cache.key(self.slot, MODEL, VOICE, style_for(self.slot), text)

    def speak(self, text, path):
        self.preflight([text])
        style = style_for(self.slot)
        key = self.cache_key(text) if self.cache else None
        if self.cache:
            try:
                cached = self.cache.get(key)
                if cached is not None:
                    validate_wav(cached)
                    Path(path).write_bytes(cached)
                    self.hits += 1
                    return
                self.cache.reserve()
            except Exception as exc:
                raise safe_cache_error(exc) from None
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
            validate_wav(raw)
        except Exception as exc:
            status = exc.code if isinstance(exc, urllib.error.HTTPError) else type(exc).__name__
            message = f"Gacrux unavailable ({status}); preview held without retry or voice substitution"
            if self.cache and isinstance(exc, urllib.error.HTTPError) and status in (429, 503):
                try:
                    until = self.cache.cool(retry_delay((exc.headers or {}).get("Retry-After")) if status == 429 else 900, f"HTTP {status}")
                    message += "; eligible after " + datetime.fromtimestamp(until, timezone.utc).isoformat()
                except Exception:
                    message += "; could not save cooldown"
            raise VoiceUnavailable(message) from None
        if self.cache:
            try:
                self.cache.save(key, raw)
            except Exception as exc:
                raise safe_cache_error(exc) from None
        Path(path).write_bytes(raw)


def prepare_morning(path, session=None, provider="gacrux"):
    """Attach measured external clips after every utterance succeeds."""
    path = Path(path)
    story = json.loads(path.read_text(encoding="utf-8"))
    shots = story["shots"]
    speech = session or Session("morning")
    speech.preflight([s["text"] for s in shots])
    directory = path.parent / provider
    directory.mkdir(exist_ok=True)
    for i, shot in enumerate(shots):
        audio = directory / f"{provider}-{i:02d}.wav"
        speech.speak(shot["text"], audio)
        if story.get("preview_quality") == "tight-v1":
            from .narration_timing import trim_edges
            trim_edges(audio)
        shot["audio"] = audio.relative_to(path.parent).as_posix()
    # Same duration equation as the current make.py renderer. Hold before pictures.
    spans = [max(float(shot.get("seconds") or 0), (.35 if i == 0 else .6) + validate_wav((path.parent / shot["audio"]).read_bytes()) + 1.15, 3.0)
             for i, shot in enumerate(shots)]
    total = sum(spans) - .9 * (len(spans)-1)
    if story.get("preview_quality") == "tight-v1":
        from .narration_timing import total_seconds
        total = total_seconds([validate_wav((path.parent / shot["audio"]).read_bytes()) for shot in shots])
    if total > float(story.get("max_seconds",90)):
        raise VoiceUnavailable(f"measured narration is {total:.1f}s, renderer limit {float(story.get('max_seconds',90)):.0f}s; preserve approved words and adjust episode planning")
    print(f"Narration ready: {len(shots)} clips; provider={provider}; {speech.calls} new segments; {speech.hits} checkpoint hits")
    # All voiced shots have audio, and must never fall back to another TTS engine.
    story["tts"] = "none"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(story, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


if __name__ == "__main__":
    import sys
    try:
        with private_session("morning") as speech:
            prepare_morning(sys.argv[1], speech)
    except VoiceUnavailable as exc:
        sys.exit(report_failure(exc))
    except Exception:
        sys.exit(report_failure(VoiceUnavailable("private narration preparation failed; no further requests")))
