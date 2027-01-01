"""Local speech inference; no hosted TTS endpoint, no API keys, no voice cloning."""
from dataclasses import dataclass
from pathlib import Path
import math
import os
import tempfile
import time
import wave
import struct
import re

MODES = {"warm": (0.5, 0.5), "suspense": (0.7, 0.3)}
MAX_CHARS = 220


@dataclass(frozen=True)
class AudioResult:
    seconds: float
    generation_seconds: float
    mode: str


def validate_text(text, mode):
    if mode not in MODES or not isinstance(text, str) or not 1 <= len(text.strip()) <= MAX_CHARS:
        raise ValueError("invalid narration request")
    if not re.search(r"[\u0900-\u097f]", text):
        raise ValueError("Hindi text required")
    if any(ord(c) < 32 and c not in "\n\t" for c in text):
        raise ValueError("invalid control character")
    return text.strip()


def check_audio(path):
    with wave.open(str(path), "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2 or not 8000 <= w.getframerate() <= 48000:
            raise ValueError("unsupported PCM")
        n = w.getnframes()
        seconds = n / w.getframerate()
        if not .3 <= seconds <= 45:
            raise ValueError("unexpected audio duration")
        pcm = w.readframes(n)
        if len(pcm) != n*2:
            raise ValueError("incomplete audio")
    samples = [x[0] for x in struct.iter_unpack("<h", pcm)]
    rms = math.sqrt(sum(x*x for x in samples)/len(samples))
    if rms < 50 or sum(abs(x) >= 32760 for x in samples)/len(samples) > .01:
        raise ValueError("silent or heavily clipped narration")
    return seconds


class ChatterboxCPU:
    """Lazy CPU model; use the stock voice, never an unlicensed reference."""
    def __init__(self):
        import torch
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        self.torch = torch
        torch.set_num_threads(min(4, os.cpu_count() or 1))
        from .download import download
        self.model = ChatterboxMultilingualTTS.from_local(download(offline=True), device="cpu")

    def generate(self, text, mode, path):
        import torchaudio
        exaggeration, cfg = MODES[mode]
        self.torch.manual_seed(42)
        with self.torch.inference_mode():
            audio = self.model.generate(text, language_id="hi", exaggeration=exaggeration, cfg_weight=cfg)
        if not self.torch.isfinite(audio).all():
            raise ValueError("nonfinite model output")
        torchaudio.save(str(path), audio.detach().cpu(), self.model.sr, encoding="PCM_S", bits_per_sample=16)


class Narrator:
    """One reusable in-process service. The worker loads the model once per batch."""
    def __init__(self, backend=None):
        self.backend = backend if backend is not None else ChatterboxCPU()

    def synthesize(self, text, mode, output):
        text = validate_text(text, mode)
        output = Path(output)
        if output.suffix.lower() != ".wav":
            raise ValueError("output must be WAV")
        output.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(suffix=".wav", dir=output.parent)
        os.close(fd)
        tmp = Path(name)
        try:
            started = time.monotonic()
            self.backend.generate(text, mode, tmp)
            elapsed = time.monotonic() - started
            duration = check_audio(tmp)
            tmp.replace(output)
            return AudioResult(duration, elapsed, mode)
        finally:
            tmp.unlink(missing_ok=True)
