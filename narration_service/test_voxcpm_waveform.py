import math
import tempfile
import unittest
import wave
from pathlib import Path
from narration_service.voxcpm_waveform import audit_samples,validate_pcm,SAMPLE_RATE,TARGET

class WaveformTests(unittest.TestCase):
    def tone(self):
        return [.2*math.sin(i*.045) for i in range(SAMPLE_RATE//2)]
    def test_clean_raw(self):
        self.assertAlmostEqual(audit_samples(self.tone())["peak"],.2,places=4)
    def test_repeated_below_scale_rail_with_larger_peak(self):
        x=self.tone()
        x[100:106]=[.16]*6
        x[400:406]=[.16]*6
        with self.assertRaisesRegex(ValueError,"AGE_FLAT_PEAKS"): audit_samples(x)
    def test_single_long_rail(self):
        x=self.tone()
        x[100:112]=[-.18]*12
        with self.assertRaisesRegex(ValueError,"AGE_FLAT_PEAKS"): audit_samples(x)
    def test_silent_nonfinite_and_short(self):
        for x in ([0.0]*24000,[float("nan")]+self.tone(),[.2]*10):
            with self.subTest(n=len(x)),self.assertRaises(ValueError): audit_samples(x)
    def test_pcm_headroom_and_length(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sample.wav"
            def write(v):
                with wave.open(str(p),"wb") as w:
                    w.setparams((1,3,48000,0,"NONE","not compressed"))
                    w.writeframes(int(v*8388608).to_bytes(3,"little",signed=True)*20)
            write(TARGET)
            self.assertEqual(validate_pcm(p,20)["samples"],20)
            with self.assertRaisesRegex(ValueError,"AGE_PCM_LENGTH"): validate_pcm(p,21)
            write(.99)
            with self.assertRaisesRegex(ValueError,"AGE_PCM_HEADROOM"): validate_pcm(p,20)
