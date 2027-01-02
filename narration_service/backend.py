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


