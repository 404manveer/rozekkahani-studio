import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from mystery.gacrux import Session, VoiceUnavailable, prepare_morning, retry_delay
from mystery.narration_cache import NarrationCache, CacheHold, LEASE, TTL
from mystery.narration_plan import attach
from mystery.studio_store import connect
from mystery.tests.test_gacrux import response


class Checkpoints(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"VOICE_FREE_TIER_CONFIRMED":"yes","GEMINI_API_KEY":"test-token","STUDIO_GACRUX_MAX_CALLS":"2"})
        env.start()
        self.addCleanup(env.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.store = connect(self.path / "private.sqlite")
        self.now = 1798480000
        self.story = self.path / "story.json"
        self.original = {"tts":"kokoro","shots":[{"text":"fixture one"},{"text":"fixture two"}]}
        self.story.write_text(json.dumps(self.original))

    def cache(self, scope="test:1", limit=16):
        return NarrationCache(self.store, scope, limit, lambda: self.now)

    def test_partial_resume_and_cooldown(self):
        called = []
        def fail_second(req, timeout):
            called.append(1)
            if len(called) == 2:
                raise urllib.error.HTTPError("https://invalid.example",429,"private",{"Retry-After":"7200"},None)
            return response()
        with self.cache().locked() as c:
            with self.assertRaisesRegex(VoiceUnavailable,"429"):
                prepare_morning(self.story,Session("morning",fail_second,c))
        self.assertEqual(json.loads(self.story.read_text()),self.original)
        self.assertEqual(len(called),2)
        self.assertEqual(self.store.cooling("gacrux",self.now)["until"],self.now+7200)
        with self.cache().locked() as c:
            with self.assertRaisesRegex(VoiceUnavailable,"cooling down"):
                prepare_morning(self.story,Session("morning",lambda *a, **k: self.fail("called during hold"),c))
        self.now += 7201
        with self.cache().locked() as c:
            def good(*a,**k):
                called.append(1)
                return response()
            ses = Session("morning",good,c)
            prepare_morning(self.story,ses)
            self.assertEqual((ses.calls,ses.hits),(1,1))
        self.assertEqual(len(called),3)
        self.assertEqual(json.loads(self.story.read_text())["tts"],"none")
        self.assertEqual(self.store.usage("gacrux",self.now)["calls"],3)

    def test_isolation_and_corruption(self):
        with self.cache().locked() as c:
            ses = Session("morning",lambda *a, **k:response(),c)
            ses.speak("fixture",self.path/"one.wav")
            key = ses.cache_key("fixture")
            self.assertNotEqual(key,Session("evening",cache=c).cache_key("fixture"))
            self.assertNotEqual(key,Session("morning",cache=self.cache("other:1")).cache_key("fixture"))
            self.store.db.run("DELETE FROM narration_chunks WHERE key=? AND idx=0",key)
            with self.assertRaisesRegex(VoiceUnavailable,"corrupt"):
                ses.speak("fixture",self.path/"two.wav")

    def test_daily_cap_shared_and_lock(self):
        with self.cache(limit=1).locked() as c:
            with self.assertRaisesRegex(CacheHold,"active"):
                with self.cache().locked():
                    pass
            Session("morning",lambda *a, **k:response(),c).speak("fixture",self.path/"x.wav")
        with self.cache("other:1",1).locked() as c:
            with self.assertRaisesRegex(VoiceUnavailable,"daily speech"):
                Session("evening",lambda *a, **k:self.fail("quota call"),c).speak("fixture",self.path/"y.wav")

    def test_expiration(self):
        with self.cache().locked() as c:
            ses=Session("morning",lambda *a, **k:response(),c)
            ses.speak("fixture",self.path/"x.wav")
            key=ses.cache_key("fixture")
        self.now += TTL+1
        with self.cache().locked() as c:
            self.assertIsNone(c.get(key))
            self.assertFalse(self.store.db.run("SELECT key FROM narration_chunks")[0])

    def test_measured_plan_preserves_audio_and_text(self):
        with self.cache().locked() as c:
            prepare_morning(self.story,Session("morning",lambda *a, **k:response(),c))
        old=json.loads(self.story.read_text())
        plan=self.path/"plan.json"
        plan.write_text(json.dumps({"shots":[{"transition":"dolly","characters":[],"timing":{}},{"transition":"cube","characters":[{"kind":"animal"}],"timing":{}}]}))
        attach(self.story,plan)
        new=json.loads(self.story.read_text())
        self.assertEqual([s["audio"] for s in old["shots"]],[s["audio"] for s in new["shots"]])
        self.assertEqual([s["text"] for s in old["shots"]],[s["text"] for s in new["shots"]])
        self.assertEqual(new["shots"][1]["expect_animals"],1)
        self.assertEqual(json.loads(plan.read_text())["shots"][0]["timing"]["audio_seconds"],1)

    def test_workflow_orders_speech_before_visuals_and_keeps_private(self):
        root = Path(__file__).resolve().parents[2]
        flow = (root/".github/workflows/test-engine.yml").read_text()
        self.assertLess(flow.index("name: Prepare selected narrator"),flow.index("name: Director - make the shot plan"))
        self.assertLess(flow.index("name: Prepare selected narrator"),flow.index("name: Make scene pictures"))
        self.assertLess(flow.index("name: Prepare selected narrator"),flow.index("name: Install engine"))
        self.assertIn("steps.narration.outcome",flow)
        self.assertNotIn("upload-artifact",flow)
        self.assertIn("STUDIO_NARRATION_SCOPE",flow)
        self.assertIn("STUDIO_NARRATION_SCOPE",(root/".github/workflows/private-evening-preview.yml").read_text())

    def test_duration_hold_and_retry_delay(self):
        original=dict(self.original,max_seconds=1)
        self.story.write_text(json.dumps(original))
        with self.assertRaisesRegex(VoiceUnavailable,"measured narration is .*renderer limit"):
            prepare_morning(self.story,Session("morning",lambda *a, **k:response()))
        self.assertEqual(json.loads(self.story.read_text()),original)
        self.assertEqual(retry_delay(None),3600)
        self.assertEqual(retry_delay("7200"),7200)


if __name__ == "__main__":
    unittest.main()
