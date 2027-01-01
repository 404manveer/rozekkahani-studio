import json
import array
import math
import wave
import io
import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mystery.gacrux import Session, VoiceUnavailable, validate_wav
from mystery.independent_narration import (LocalSession, LocalUnavailable, PreparedSession,
    direction, prepare, split_word_safe, MODEL, DadiMorningSession)
from mystery.narration_cache import NarrationCache, CacheHold
from mystery.studio_store import connect
from mystery.tests.test_gacrux import response
from narration_service.backend import Narrator
from narration_service.test_backend import Fake


def tone(amplitude=2000):
    return array.array("h", (round(amplitude*math.sin(2*math.pi*220*i/24000))
                            for i in range(24000))).tobytes()


class ToneFake(Fake):
    def generate(self, text, mode, path):
        self.calls.append((text,mode))
        with wave.open(str(path),"wb") as w:
            w.setparams((1,2,24000,0,"NONE","not compressed"))
            w.writeframes(tone())


def tone_response():
    result=json.load(response())
    f=io.BytesIO()
    with wave.open(f,"wb") as w:
        w.setparams((1,2,24000,0,"NONE","not compressed"))
        w.writeframes(tone())
    result["steps"][0]["content"][0]["data"]=base64.b64encode(f.getvalue()).decode()
    return io.BytesIO(json.dumps(result).encode())


class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.store=connect(self.root/"private.sqlite")
        self.cache=NarrationCache(self.store,"test:1",clock=lambda:1798480000)
        self.story=self.root/"story.json"
        self.texts=["कृपया सुनिए।","ज़रा ठहरिए।"]
        self.original={"tts":"kokoro","shots":[{"text":t} for t in self.texts]}
        self.story.write_text(json.dumps(self.original))
        self.fake=ToneFake()
        self.local=lambda s,g,c: LocalSession(s,g,c,factory=lambda:Narrator(self.fake))
        self.env=patch.dict("os.environ",{"GEMINI_API_KEY":"test","VOICE_FREE_TIER_CONFIRMED":"yes"})
        self.env.start();self.addCleanup(self.env.stop)

    def fallback(self,*a,**k):
        return Session(*a,opener=lambda *_a,**_k:tone_response(),**k)

    def test_exact_split_and_profile(self):
        t=" ".join(["कृपया सुनिए।"]*40)
        chunks=split_word_safe(t)
        self.assertEqual(" ".join(chunks), t)
        self.assertTrue(all(len(c)<=220 for c in chunks))
        self.assertEqual(direction("morning","lesson"),("warm",1.0))
        self.assertEqual(direction("evening","suspense"),("suspense",.92))

    def test_local_primary_cache_and_no_gemini(self):
        with self.cache.locked():
            p=prepare("morning",self.story,"lesson",self.cache,local_factory=self.local,
                      fallback_factory=lambda *a,**k:self.fail("fallback on success"))
            self.assertEqual(p,"independent")
            self.assertEqual([t for t,_ in self.fake.calls],self.texts)
            self.assertEqual(self.store.usage("gacrux",1798480000)["calls"],0)
            self.story.write_text(json.dumps(self.original))
            prepare("morning",self.story,"lesson",self.cache,local_factory=self.local)
            self.assertEqual(len(self.fake.calls),2)
            shots=json.loads(self.story.read_text())["shots"]
            self.assertEqual([x["text"] for x in shots],self.texts)
            self.assertTrue(all(x["audio"].startswith("independent/") for x in shots))

    def test_gacrux_cooldown_does_not_block_local(self):
        self.store.cool("gacrux",1798487200,"HTTP 429")
        with self.cache.locked():
            self.assertEqual(prepare("morning",self.story,"lesson",self.cache,local_factory=self.local),"independent")

    def test_fallback_changes_whole_track(self):
        class FailSecond(LocalSession):
            def speak(self,text,path):
                if text==self_outer.texts[1]:
                    raise LocalUnavailable("test failure")
                return super().speak(text,path)
        self_outer=self
        with self.cache.locked():
            p=prepare("morning",self.story,"lesson",self.cache,
                      local_factory=lambda s,g,c:FailSecond(s,g,c,factory=lambda:Narrator(self.fake)),
                      fallback_factory=self.fallback)
            self.assertEqual(p,"gacrux")
            self.assertTrue(all(s["audio"].startswith("gacrux/") for s in json.loads(self.story.read_text())["shots"]))
            self.assertEqual(self.store.usage("gacrux",1798480000)["calls"],2)
            self.assertTrue(self.cache.has(self.local("morning","lesson",self.cache).key(self.texts[0])))

    def test_storage_failure_does_not_fallback(self):
        with self.cache.locked():
            with patch.object(self.cache,"get",side_effect=CacheHold("corrupt audio")):
                with self.assertRaisesRegex(VoiceUnavailable,"corrupt"):
                    prepare("morning",self.story,"lesson",self.cache,local_factory=self.local,
                            fallback_factory=lambda *a,**k:self.fail("fallback on storage error"))
            self.assertEqual(json.loads(self.story.read_text()),self.original)

    def test_evening_prepared_manifest_and_tempo(self):
        story={"cast": {"man":{"type":"man"}},"shots":[{"voices":[{"who":"narrator","text":self.texts[0]},
                  {"who":"man","text":self.texts[1]}]}]}
        self.story.write_text(json.dumps(story))
        with self.cache.locked():
            self.assertEqual(prepare("evening",self.story,"horror",self.cache,local_factory=self.local),"independent")
        self.assertEqual(json.loads(self.story.read_text()),story)
        ready=PreparedSession(self.story)
        self.assertGreater(validate_wav(ready.raw(self.texts[0])),1.04)
        with self.assertRaisesRegex(VoiceUnavailable,"does not match"):
            ready.raw(self.texts[1])
        self.assertEqual(self.fake.calls,[(self.texts[0],"suspense")])

    def test_cleanup_failure_holds_and_reuses_cached_source(self):
        with self.cache.locked():
            with patch("mystery.narration_cleanup.clean",side_effect=ValueError("bad filter")):
                with self.assertRaisesRegex(VoiceUnavailable,"cleanup held"):
                    prepare("morning",self.story,"lesson",self.cache,local_factory=self.local,
                            fallback_factory=lambda *a,**k:self.fail("cleanup failure triggered fallback"))
            self.assertEqual(json.loads(self.story.read_text()),self.original)
            self.assertTrue(self.cache.has(self.local("morning","lesson",self.cache).key(self.texts[0])))
            self.assertEqual(prepare("morning",self.story,"lesson",self.cache,local_factory=self.local),"independent")
            self.assertEqual(len(self.fake.calls),2)

    def test_private_dadi_render_keeps_exact_text_and_never_caches_voice(self):
        from mystery.independent_narration import run_track
        with self.cache.locked():
            session=DadiMorningSession(self.cache,Narrator(self.fake))
            with patch.object(self.cache,"save",side_effect=AssertionError("private voice cached")):
                run_track("morning",self.story,session,"dadi")
            result=json.loads(self.story.read_text())
            self.assertEqual([x["text"] for x in result["shots"]],self.texts)
            self.assertTrue(all(x["audio"].startswith("dadi/") for x in result["shots"]))
            self.assertEqual(session.calls,2)

    def test_dadi_install_failure_does_not_change_voice(self):
        with self.assertRaisesRegex(VoiceUnavailable,"Dadi CPU"):
            prepare("morning",self.story,"lesson",self.cache,local_ready=False,
                    primary="dadi",fallback_factory=lambda *a,**k:self.fail("voice switch"))

    def test_cooldown_fallback_hold_no_partial_story(self):
        self.store.cool("gacrux",1798487200,"HTTP 429")
        with self.cache.locked():
            with self.assertRaisesRegex(VoiceUnavailable,"fallback held"):
                prepare("morning", self.story,"lesson",self.cache,local_ready=False,
                        fallback_factory=self.fallback)
        self.assertEqual(json.loads(self.story.read_text()),self.original)


if __name__=="__main__":
    unittest.main()
