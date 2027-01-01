import tempfile
from pathlib import Path
import struct
import unittest
import wave
from narration_service.audition.expression import plan,apply_envelopes,pcm_for_asr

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

    def test_invalid_timestamps_are_never_used(self):
        items=aligned(["क","लेकिन","ख","बेटा"])
        items[1]["probability"]=None
        items[3]["start"]=float("nan")
        self.assertEqual(plan("क लेकिन ख बेटा",items,3),[])
        items=aligned(["क","लेकिन","ख","बेटा"])
        items[1]["start"]=None
        self.assertEqual(plan("क लेकिन ख बेटा",items,3),[])

    def test_scalar_conversion_and_full_candidate_serialization(self):
        import json
        from types import SimpleNamespace
        from narration_service.audition.expression import create_expression
        class Scalar:
            def __init__(self,value): self.value=value
            def __float__(self): return float(self.value)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            wav=root/"raw-00.wav"
            with wave.open(str(wav),"wb") as w:
                w.setparams((1,2,8000,0,"NONE","not compressed"))
                w.writeframes(struct.pack("<h",1000)*24000)
            (root/"manifest.json").write_text(json.dumps({"revision":"fixture","beats":[{"text":"क लेकिन ख बेटा"}]}),encoding="utf8")
            raw=aligned(["क","लेकिन","ख","बेटा"])
            words=[SimpleNamespace(word=x["word"],start=Scalar(x["start"]),end=Scalar(x["end"]),probability=Scalar(x["probability"])) for x in raw]
            class FakeModel:
                def __init__(self,*a,**kw): pass
                def transcribe(self,audio,**kw):
                    import numpy as np
                    assert kw["word_timestamps"]
                    assert isinstance(audio,np.ndarray), "File decoder must never receive a path"
                    assert audio.dtype==np.float32
                    assert audio.shape==(48000,)
                    return iter([SimpleNamespace(words=words)]),None
            create_expression(root,Path("fake"),model_factory=FakeModel)
            result=json.loads((root/"expression-report.json").read_text())
            self.assertEqual(result["edits"],2)
            self.assertTrue((root/"expressive.wav").is_file())


    def test_pcm_resampling_avoids_file_decoder_and_preserves_original(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"source.wav"
            with wave.open(str(path),"wb") as w:
                w.setparams((1,2,24000,0,"NONE","not compressed"))
                w.writeframes(struct.pack("<h",1234)*24000)
            original=path.read_bytes()
            arr=pcm_for_asr(path)
            self.assertEqual(arr.shape,(16000,))
            self.assertEqual(arr.dtype,np.float32)
            self.assertTrue(np.isfinite(arr).all())
            self.assertAlmostEqual(float(arr[100]),1234/32768,places=4)
            self.assertEqual(path.read_bytes(),original)
