import io
import os
import struct
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch
from mystery.narration_timing import span_seconds,total_seconds,trim_edges,safe_keys,LEAD,TAIL,TR
from director.validate_images import question,corrected_prompt

class Quality(unittest.TestCase):
    def test_pause_budget(self):
        self.assertAlmostEqual(LEAD+TAIL-TR,.18)
        self.assertAlmostEqual(total_seconds([4]*13),52+.20+.22+12*.18)
        self.assertAlmostEqual(span_seconds(.5),.8)

    def test_trim_only_edges(self):
        rate=8000
        values=[0]*4000+[400]*800+[0]*2000+[400]*800+[0]*4000
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.wav"
            with wave.open(str(p),"wb") as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate)
                w.writeframes(struct.pack("<"+"h"*len(values),*values))
            self.assertAlmostEqual(trim_edges(p),.8)
            with wave.open(str(p),"rb") as w:
                self.assertEqual(w.readframes(w.getnframes()),struct.pack("<"+"h"*5200,*values[3200:-3200]))

    def test_camera_fit(self):
        for w,h in [(720,1280),(1024,1024),(512,1024)]:
            keys=safe_keys(w,h,0,2)
            self.assertEqual(keys[0]["S"],keys[1]["S"])
            self.assertLessEqual(w*keys[0]["S"],1080)
            self.assertLessEqual(h*keys[0]["S"],1920)
            self.assertEqual(keys[0]["fx"],w/2)
    
    def test_strict_source_prompt(self):
        shot={"acceptance":[],"narration":"fixture","gemini_prompt":"fixture"}
        with patch.dict(os.environ,{"STUDIO_STRICT_VISUALS":"yes"}):
            crit,_=question(shot)
            self.assertEqual({x["id"] for x in crit},{"anatomy","headroom"})
            self.assertTrue(all(x["critical"] for x in crit))
            self.assertIn("exactly two arms",corrected_prompt(shot,[{"id":"anatomy","status":"FAIL"}]))

    def test_render_classifier(self):
        from director.preview_quality import classify
        self.assertEqual(classify({"anatomy":False,"framing":True}),"FAIL")
        self.assertEqual(classify({"anatomy":True}),"UNVERIFIED")
        self.assertEqual(classify({"anatomy":True,"framing":True}),"PASS")
        self.assertEqual(classify({"anatomy":"true","framing":True}),"UNVERIFIED")

    def test_workflow_holds(self):
        flow=(Path(__file__).resolve().parents[2]/".github/workflows/test-engine.yml").read_text()
        start=flow.index("id: image_gate")
        end=flow.index("name: Tell Telegram pictures",start)
        self.assertNotIn("continue-on-error",flow[start:end])
        self.assertIn("sampled anatomy/framing",flow)
        self.assertIn("narration_timing.py engine/",flow)

if __name__=="__main__":unittest.main()
