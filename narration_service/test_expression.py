import tempfile
from pathlib import Path
import struct
import unittest
import wave
from narration_service.audition.expression import plan,apply_envelopes

def aligned(tokens,prob=.95):
    return [{"word":word,"start":i*.6,"end":i*.6+.25,"probability":prob} for i,word in enumerate(tokens)]

class ExpressionTests(unittest.TestCase):
    def test_exact_cues_not_random(self):
        tokens=["क","लेकिन","ख","बेटा"]
        edits=plan(" ".join(tokens),aligned(tokens),3)
        self.assertEqual([e["kind"] for e in edits],["contrast","gentle"])
        self.assertGreater(edits[0]["gain_db"],0)
        self.assertLess(edits[1]["gain_db"],0)
    def test_low_confidence_or_missing_words_untouched(self):
        self.assertEqual(plan("क लेकिन ख",aligned(["क","लेकिन","ख"],.5),2),[])
        self.assertEqual(plan("क लेकिन ख ग घ च",aligned(["लेकिन","च"]),2),[])
    def test_smooth_gain_unchanged_duration_and_no_new_clipping(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"a.wav",Path(d)/"b.wav"
            raw=[1000,-1000]*4000
            with wave.open(str(a),"wb") as w:
                w.setparams((1,2,8000,0,"NONE","not compressed"))
                w.writeframes(struct.pack("<"+"h"*len(raw),*raw))
            edits=apply_envelopes(a,b,[{"start":.2,"end":.4,"gain_db":1.8}])
            self.assertEqual(len(edits),1)
            with wave.open(str(b),"rb") as w:
                self.assertEqual(w.getnframes(),len(raw))
                out=[i[0] for i in struct.iter_unpack("<h",w.readframes(w.getnframes()))]
            self.assertEqual(out[:1600],raw[:1600])
            self.assertEqual(out[3200:],raw[3200:])
            self.assertGreater(max(out),1000)
    def test_loud_word_not_boosted_into_clipping(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"a.wav",Path(d)/"b.wav"
            with wave.open(str(a),"wb") as w:
                w.setparams((1,2,8000,0,"NONE","not compressed"))
                w.writeframes(struct.pack("<h",32700)*8000)
            self.assertEqual(apply_envelopes(a,b,[{"start":.1,"end":.5,"gain_db":2}]),[])
