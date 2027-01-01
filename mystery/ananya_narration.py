"""Approved Ananya D adapter for private shot-based renders.

Direction is planned once in story order. Exact-text checkpoints include the
native speed and gain; no ASR, voice reference, paid fallback or text rewrite.
"""
from contextlib import redirect_stdout, redirect_stderr
import os
from pathlib import Path
import tempfile
import time

from narration_service.audition.contracts import Sample, STYLES
from narration_service.audition.directed import plan, gentle_gain
from .gacrux import VoiceUnavailable, safe_cache_error, validate_wav
from .independent_narration import MAX_SEGMENTS, MAX_SECONDS, split_word_safe, join_pcm

REVISION = "8e89ae2a718ee4bb893c67d67657e520e6112faf"
MODEL = "kitten-tts-2-mini-int8-" + REVISION


class AnanyaSession:
    def __init__(self, slot, genre, cache, factory=None, clock=time.monotonic):
        self.slot, self.cache, self.factory, self.clock = slot, cache, factory, clock
        self.genre = {"psychological": "suspense", "interactive": "mystery"}.get(genre, genre)
        if self.genre not in STYLES:
            raise VoiceUnavailable("unsupported Ananya story genre")
        self.start = clock()
        self.calls = self.hits = 0
        self.backend = None
        self.directions = {}

    def key(self, text, direction):
        profile = f"directed-v1:speed={direction.speed:.2f}:gain={direction.gain_db:.2f}"
        return self.cache.key(self.slot, MODEL, "Ananya", profile, text)

    def preflight(self, texts):
        if not texts:
            raise VoiceUnavailable("empty Ananya narration")
        # Identical repeated lines use the first direction, as the evening
        # renderer indexes prepared audio by exact text rather than position.
        for text, direction in zip(texts, plan(texts)):
            self.directions.setdefault(text, direction)
        keys = {self.key(chunk, self.directions[text])
                for text in texts for chunk in split_word_safe(text)}
        try:
            missing = sum(not self.cache.has(key) for key in keys)
        except Exception as exc:
            raise safe_cache_error(exc) from None
        if self.calls + missing > MAX_SEGMENTS:
            raise VoiceUnavailable("Ananya private speech segment cap")

    def segment(self, text, direction):
        key = self.key(text, direction)
        try:
            raw = self.cache.get(key)
            if raw is not None:
                validate_wav(raw)
                self.hits += 1
                return raw
        except Exception as exc:
            raise safe_cache_error(exc) from None
        if self.calls >= MAX_SEGMENTS or self.clock() - self.start > MAX_SECONDS:
            raise VoiceUnavailable("Ananya private speech compute allowance reached")
        try:
            self.cache.reserve_local()
        except Exception as exc:
            raise safe_cache_error(exc) from None
        self.calls += 1
        try:
            from narration_service.backend import check_audio
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "speech.wav"
                with open(os.devnull, "w") as quiet, redirect_stdout(quiet), redirect_stderr(quiet):
                    if self.backend is None:
                        if self.factory:
                            self.backend = self.factory()
                        else:
                            from narration_service.audition.providers import KittenAnanya
                            model = Path(os.environ["STUDIO_ANANYA_MODEL"])
                            if (model / "revision.txt").read_text().strip() != REVISION:
                                raise ValueError("model revision mismatch")
                            self.backend = KittenAnanya(model, "cpu")
                    self.backend.synthesize_at(Sample(self.genre, text), path, direction.speed)
                duration = check_audio(path)
                gentle_gain(path, direction.gain_db)
                if abs(check_audio(path) - duration) > .001:
                    raise ValueError("audio duration changed")
                raw = path.read_bytes()
                validate_wav(raw)
        except Exception as exc:
            raise VoiceUnavailable("Ananya synthesis held (" + type(exc).__name__ + "); no voice switch") from None
        try:
            self.cache.save(key, raw)
        except Exception as exc:
            raise safe_cache_error(exc) from None
        return raw

    def speak(self, text, path):
        if text not in self.directions:
            raise VoiceUnavailable("Ananya narration was not preflighted")
        clips = [self.segment(chunk, self.directions[text]) for chunk in split_word_safe(text)]
        Path(path).write_bytes(clips[0] if len(clips) == 1 else join_pcm(clips, delay=.08))
