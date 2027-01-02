import json
import math
import struct
import tempfile
import unittest
import wave
from pathlib import Path
from narration_service.multi_engine_audition import mix,prepare_source
from narration_service.character_story_audition import CAST,ALTERNATE_B,parse_story

class MixTests(unittest.TestCase):
    def test_exact_turn_replacement(self):
        turns=parse_story("\n".join(f"{who}|calm|क ख ग घ च छ ज झ ट ठ।" for who in ("narrator","a","b","a","b","a","b","a","b","narrator")))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); alt=root/"alt";alt.mkdir()
            (root/"story.json").write_text(json.dumps(turns),encoding="utf8")
            raw=b"".join(struct.pack("<h",round(7000*math.sin(2*math.pi*173.3*i/24000))) for i in range(72000))
            other=b"".join(struct.pack("<h",round(6000*math.sin(2*math.pi*270.3*i/24000))) for i in range(72000))
            def make(path,body):
                with wave.open(str(path),"wb") as w:
                    w.setparams((1,2,24000,0,"NONE","not compressed"));w.writeframes(body)
            for i,t in enumerate(turns,1):
                make(root/f"turn_{i:02d}.wav",raw)
                if t["who"]=="a":make(alt/f"{i:02d}.wav",other)
            (root/"timing.json").write_text(json.dumps({"voices":dict(CAST,b=ALTERNATE_B),"turns":[{"who":t["who"],"mood":t["mood"],"start":i*3,"end":i*3+3} for i,t in enumerate(turns)]}),encoding="utf8")
            target=root/"mixed.wav"; mix(root,alt,target)
            result=json.loads(target.with_suffix(".json").read_text())
            self.assertEqual([t["who"] for t in result["turns"]],[t["who"] for t in turns])
            self.assertIn("hf_beta",result["voices"]["a"])
            with wave.open(str(target),"rb") as w:
                for i,t in enumerate(turns):
                    if i:w.readframes(round(.08*24000))
                    self.assertEqual(w.readframes(72000),other if t["who"]=="a" else raw)
            (alt/"02.wav").unlink()
            with self.assertRaisesRegex(ValueError,"MIX_CANDIDATE_COVERAGE"): mix(root,alt,root/"held.wav")
            self.assertFalse((root/"held.wav").exists())
    def test_cast_must_be_confirmed(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,"MIX_CAST_UNCONFIRMED"):
                prepare_source(json.dumps({"cast":{"a":{"name":"adult"},"b":{"name":"Maa"}}}),Path(d))
