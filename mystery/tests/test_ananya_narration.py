import json
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from mystery.ananya_narration import AnanyaSession
from mystery.gacrux import VoiceUnavailable
from mystery.independent_narration import prepare, prepare_evening, PreparedSession
from mystery.narration_cache import NarrationCache
from mystery.studio_store import connect
from mystery.tests.test_independent_narration import tone


class Fake:
    def __init__(self):
        self.calls = []

    def synthesize_at(self, sample, path, speed):
        self.calls.append((sample.text, speed))
        with wave.open(str(path), "wb") as out:
            out.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            out.writeframes(tone())


class Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cache = NarrationCache(connect(self.root / "private.sqlite"), "test:1", clock=lambda:1798480000)
        self.fake = Fake()
        self.texts = ["कृपया सुनिए।", "अचानक कुछ हुआ।"]
        self.story = self.root / "story.json"

    def session(self, slot, genre):
        return AnanyaSession(slot, genre, self.cache, factory=lambda: self.fake)

    def test_morning_direction_cache_no_fallback(self):
        original = {"tts":"kokoro","shots":[{"text":t} for t in self.texts]}
        with self.cache.locked(), patch("mystery.ananya_narration.AnanyaSession", side_effect=lambda s,g,c: self.session(s,g)):
            for _ in range(2):
                self.story.write_text(json.dumps(original))
                self.assertEqual(prepare("morning",self.story,"lesson",self.cache,primary="ananya",
                    fallback_factory=lambda *a,**k:self.fail("fallback")), "ananya")
            result = json.loads(self.story.read_text())
            self.assertEqual(result["tts"],"none")
            self.assertEqual([x["text"] for x in result["shots"]],self.texts)
            self.assertTrue(all(x["audio"].startswith("ananya/") for x in result["shots"]))
            self.assertEqual(self.fake.calls, list(zip(self.texts,[.86,.94])))

    def test_evening_exact_manifest_and_no_speech_for_dialogue(self):
        story={"cast":{"man":{"type":"man"}},"shots":[{"voices":[
            {"who":"narrator","text":self.texts[0]}, {"who":"man","text":self.texts[1]}]}]}
        self.story.write_text(json.dumps(story))
        with self.cache.locked():
            prepare_evening(self.story,self.session("evening","psychological"),"ananya")
        prepared=PreparedSession(self.story)
        self.assertTrue(prepared.raw(self.texts[0]))
        with self.assertRaises(VoiceUnavailable):
            prepared.raw(self.texts[1])
        self.assertEqual(self.fake.calls,[(self.texts[0],.86)])

    def test_unavailable_never_falls_back(self):
        with self.assertRaisesRegex(VoiceUnavailable,"no voice switch"):
            prepare("morning",self.story,"lesson",self.cache,local_ready=False,primary="ananya",
                    fallback_factory=lambda *a,**k:self.fail("fallback"))
