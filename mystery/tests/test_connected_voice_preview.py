import tempfile
import unittest
from pathlib import Path
import wave
import struct

from mystery.connected_voice_preview import group_text, concatenate, edits, words, GAP


class ConnectedVoiceTests(unittest.TestCase):
    def test_exact_grouping(self):
        lines = ["अच्छा। " * 9, "समय की बात। " * 9, "ठीक है।"]
        parts = group_text(lines)
        self.assertEqual(" ".join(parts), " ".join(" ".join(lines).split()))
        self.assertTrue(all(len(p)<=220 for p in parts))
        self.assertTrue(parts[0].endswith("।"))
        self.assertEqual(group_text(["पहला।", "दूसरा।"]), ["पहला। दूसरा।"])

    def test_missing_input(self):
        for lines in ([],[""],["हाँ"," "]):
            with self.assertRaises(ValueError):
                group_text(lines)

    def test_audio_join(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            rate=8000
            content=struct.pack("<h",1000)*1600 + b"\0"*3200 + struct.pack("<h",1000)*1600
            clips=[root/"a.wav",root/"b.wav"]
            for path in clips:
                with wave.open(str(path),"wb") as w:
                    w.setparams((1,2,rate,0,"NONE","not compressed"))
                    w.writeframes(content)
            out=root/"out.wav"
            spans=concatenate(clips,out)
            self.assertEqual(spans[0],{"start":0.0,"end":.6})
            self.assertAlmostEqual(spans[1]["start"],.6+GAP)
            with wave.open(str(out),"rb") as w:
                self.assertEqual(w.readframes(w.getnframes()),content+b"\0"*(round(rate*GAP)*2)+content)

    def test_asr_differences(self):
        self.assertEqual(edits("हाँ, ठीक है।","हाँ ठीक है"), [])
        self.assertEqual(words("की"), ["की"])
        self.assertEqual(edits("घर जाना","घर खाना"), [{"kind":"substitution","expected":"जाना","heard":"खाना"}])
        self.assertEqual(edits("घर जाना","घर"), [{"kind":"missing","expected":"जाना"}])
        self.assertEqual(edits("घर","घर जाना"), [{"kind":"extra","heard":"जाना"}])

    def test_long_audio_is_not_limited_to_single_clip(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root/"a.wav"
            with wave.open(str(p),"wb") as w:
                w.setparams((1,2,8000,0,"NONE","not compressed"))
                w.writeframes(struct.pack("<h",1000)*8000*25)
            spans=concatenate([p,p],root/"full.wav")
            self.assertGreater(spans[-1]["end"],45)


if __name__=="__main__":
    unittest.main()
