import base64
import io
import json
import struct
import urllib.error
import wave

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mystery.gacrux import Session, VoiceUnavailable, prepare_morning


def response(amplitude=2000):
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(struct.pack("<h", amplitude) * 24000)
    return io.BytesIO(json.dumps({"steps": [{"type": "model_output", "content": [
        {"type": "audio", "data": base64.b64encode(f.getvalue()).decode()}]}]}).encode())


class TestGacrux(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "VOICE_FREE_TIER_CONFIRMED": "yes", "GEMINI_API_KEY": "fake-key",
            "STUDIO_GACRUX_MAX_CALLS": "2"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)

    def test_exact_words_and_morning_direction(self):
        requests = []
        def opener(req, timeout):
            requests.append(json.loads(req.data))
            return response()
        p = self.tmp / "story.json"
        original = {"shots": [{"text": "क्या हुआ?"}, {"text": "ठीक है।"}], "tts": "kokoro"}
        p.write_text(json.dumps(original))
        prepare_morning(p, Session("morning", opener))
        new = json.loads(p.read_text())
        self.assertEqual(new["tts"], "none")
        self.assertEqual([s["text"] for s in new["shots"]], [s["text"] for s in original["shots"]])
        for i, (s, r) in enumerate(zip(new["shots"], requests)):
            self.assertTrue((self.tmp / s["audio"]).is_file())
            content = r["input"][0]["content"][0]
            self.assertEqual(content["text"], original["shots"][i]["text"])
            self.assertIn("family story", content["annotations"][0]["style"])
            self.assertEqual(r["generation_config"]["speech_config"], [{"voice": "Gacrux"}])

    def test_cap_blocks_before_calls(self):
        def opener(*args, **kwargs):
            self.fail("unexpected HTTP")
        p = self.tmp / "story.json"
        p.write_text(json.dumps({"shots": [{"text": "हाँ"}] * 3}))
        with self.assertRaisesRegex(VoiceUnavailable, "cap"):
            prepare_morning(p, Session("morning", opener))
        self.assertFalse((self.tmp / "gacrux").exists())

    def test_free_confirmation_required(self):
        os.environ.pop("VOICE_FREE_TIER_CONFIRMED")
        with self.assertRaisesRegex(VoiceUnavailable, "not confirmed"):
            Session("evening")

    def test_quota_failure_no_retry_or_partial_story_update(self):
        n = 0
        def opener(*args, **kwargs):
            nonlocal n
            n += 1
            if n == 1:
                return response()
            raise urllib.error.HTTPError("https://invalid.example", 429, "private", {}, None)
        p = self.tmp / "story.json"
        original = json.dumps({"tts": "kokoro", "shots": [{"text": "हाँ"}, {"text": "नहीं"}]})
        p.write_text(original)
        with self.assertRaisesRegex(VoiceUnavailable, "429"):
            prepare_morning(p, Session("morning", opener))
        self.assertEqual(n, 2)
        self.assertEqual(p.read_text(), original)

    def test_invalid_audio_holds_preview(self):
        s = Session("evening", lambda *a, **kw: response(0))
        with self.assertRaisesRegex(VoiceUnavailable, "unavailable"):
            s.speak("हाँ", self.tmp / "speech.wav")
        self.assertFalse((self.tmp / "speech.wav").exists())


    def test_measured_duration_cap_is_explicit(self):
        p=self.tmp/"story.json"
        original={"shots":[{"text":"क"}],"tts":"kokoro","max_seconds":1}
        p.write_text(json.dumps(original))
        with self.assertRaisesRegex(VoiceUnavailable,r"measured narration is [0-9.]+s, renderer limit 1s"):
            prepare_morning(p,Session("morning",lambda *a,**kw:response()))
        self.assertEqual(json.loads(p.read_text()),original)
        original["max_seconds"]=150
        p.write_text(json.dumps(original))
        prepare_morning(p,Session("morning",lambda *a,**kw:response()))
        self.assertEqual(json.loads(p.read_text())["shots"][0]["text"],"क")
