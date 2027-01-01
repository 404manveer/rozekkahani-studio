import json
from pathlib import Path
import struct
import tempfile
import unittest
import wave
from narration_service.audition.directed import plan,gentle_gain,generate

class DirectedTests(unittest.TestCase):
    def test_structural_arc_without_keywords(self):
        directions=plan(["क ख।","ग घ।","च छ।"])
        self.assertEqual([p.label for p in directions],["curious","natural","warm"])
        self.assertNotEqual(directions[0].speed,directions[-1].speed)
    def test_explicit_tones_and_conflict(self):
        directions=plan(["बेटा।","लेकिन।","बेटी लेकिन।","ग।"])
        self.assertEqual([p.label for p in directions],["gentle","emphasis","natural","warm"])
        self.assertGreater(directions[1].speed,directions[0].speed)
    def test_same_thought_continuation(self):
        a,b,c=plan(["क लेकिन","ग घ।","च छ।"])
        self.assertEqual((a.label,a.speed,a.gain_db),(b.label,b.speed,b.gain_db))
        self.assertEqual(c.label,"warm")
    def test_no_asr_needed_to_generate_valid_full_story(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            groups=["क ख।","ग घ।","च छ।"]
            source=root/"source.json"
            source.write_text(json.dumps({"genre":"lesson","groups":groups,"text":" ".join(groups)}),encoding="utf8")
            calls=[]
            class FakeBackend:
                def synthesize_at(self,sample,path,speed):
                    calls.append((sample.text,speed))
                    with wave.open(str(path),"wb") as w:
                        w.setparams((1,2,8000,0,"NONE","not compressed"))
                        w.writeframes(struct.pack("<h",1000)*8000)
            generate(FakeBackend(),source,root/"result","fixture")
            self.assertEqual([x[0] for x in calls],groups)
            result=json.loads((root/"result/directed-report.json").read_text())
            self.assertEqual(result["changed_beats"],2)
            self.assertTrue((root/"result/directed.wav").is_file())
            self.assertEqual([x["speed"] for x in result["beats"]],[.88,.90,.87])
    def test_peak_headroom_and_no_duration_change(self):
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"clip.wav"
            with wave.open(str(f),"wb") as w:
                w.setparams((1,2,8000,0,"NONE","not compressed"))
                w.writeframes(struct.pack("<h",32700)*8000)
            before=f.read_bytes()
            self.assertEqual(gentle_gain(f,1.5),0)
            self.assertEqual(f.read_bytes(),before)
