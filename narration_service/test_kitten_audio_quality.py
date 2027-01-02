import math
import unittest
import wave
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from narration_service.kitten_audio_quality import allow_unclipped_output, check_raw, check_pcm, story_gain, TARGET

class QualityTests(unittest.TestCase):
    def test_limit_contract(self):
        vocoder=SimpleNamespace(audio_limit=.99)
        model=SimpleNamespace(codec=SimpleNamespace(s3gen=SimpleNamespace(mel2wav=vocoder)))
        allow_unclipped_output(model)
        self.assertEqual(vocoder.audio_limit,8)
        with self.assertRaisesRegex(ValueError,"VOCODER_LIMIT_CHANGED"):
            allow_unclipped_output(model)
    def test_below_full_scale_clip_rejected(self):
        # Reproduce the observed sub-full-scale flat rail, without user audio.
        x=([0,.3,.99,.99,.99,.99,.99,.99,.99,.99,.2,0,-.4]*3)
        with self.assertRaisesRegex(ValueError,"SATURATED_PEAKS"):
            check_raw(x)
        with TemporaryDirectory() as folder:
            p=Path(folder)/"audio.wav"
            with wave.open(str(p),"wb") as w:
                w.setparams((1,2,24000,0,"NONE","not compressed"))
                w.writeframes(b"".join(struct.pack("<h",round(v*18000)) for v in x))
            with self.assertRaisesRegex(ValueError,"SATURATED_PEAKS"):
                check_pcm(p)
    def test_gain_preserves_relative_levels_and_does_not_boost(self):
        self.assertEqual(story_gain([[0,.2,-.4,0]]),1)
        gain=story_gain([[0,2,-1,0],[0,.5,-.2,0]])
        self.assertAlmostEqual(gain,TARGET/2)
        self.assertAlmostEqual(2*gain/(.5*gain),4)
        with self.assertRaisesRegex(ValueError,"RAW_PEAK_UNSAFE"):
            check_raw([0,8,0])
        with self.assertRaisesRegex(ValueError,"INVALID_AUDIO"):
            check_raw([0,float("nan"),0])
