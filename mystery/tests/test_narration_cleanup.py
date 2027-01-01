import array
import math
import random
import shutil
import tempfile
import unittest
from pathlib import Path
from mystery.narration_cleanup import (clean, pcm, write_pcm, fade_quiet_tail,
                                         quiet_tail, rms, reduce_pause_noise)

class CleanupTests(unittest.TestCase):
    def test_quiet_tail_only(self):
        rate=8000
        s=array.array("h",[2000]*(rate*2)+[30]*rate)
        before=s[:rate*2]
        report=fade_quiet_tail(s,rate)
        self.assertEqual(report["tail_status"],"QUIET_TAIL_FADED")
        self.assertEqual(s[:rate*2],before)
        self.assertEqual(s[-100:],array.array("h",[0]*100))
        self.assertEqual(len(s),rate*3)

    def test_loud_tail_not_deleted(self):
        s=array.array("h",[1000]*8000)
        before=s[:]
        self.assertIsNone(quiet_tail(s,8000))
        self.assertEqual(fade_quiet_tail(s,8000)["tail_status"],"REVIEW_TAIL")
        self.assertEqual(s,before)

    def test_pause_reduction_bounded_and_voice_guard(self):
        r=8000
        data=array.array("h",[1800]*r+[60]*r+[1800]*r)
        original=data[:]
        reduce_pause_noise(data,r)
        self.assertEqual(data[:r],original[:r])
        self.assertEqual(data[-r:],original[-r:])
        self.assertEqual(data[r+r//2],24)
        self.assertEqual(len(data),len(original))

    def test_no_fade_if_source_tail_is_audible(self):
        r=8000
        original=array.array("h",[2000]*r+[300]*r)
        filtered=array.array("h",[2000]*r+[20]*r)
        prior=filtered[:]
        self.assertEqual(fade_quiet_tail(filtered,r,reference=original)["tail_status"],"REVIEW_TAIL")
        self.assertEqual(filtered,prior)

    @unittest.skipUnless(shutil.which("ffmpeg"),"ffmpeg needed")
    def test_filter_keeps_duration_and_reduces_fixture_noise(self):
        r=24000; rng=random.Random(42)
        v=array.array("h",(round(3000*math.sin(2*math.pi*210*i/r)+rng.randint(-200,200))
                          for i in range(r*2)))
        v.extend(rng.randint(-80,80) for _ in range(r//2))
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"a.wav",Path(d)/"b.wav"
            write_pcm(a,r,v)
            report=clean(a,b)
            rate,out=pcm(b)
            self.assertEqual(rate,r)
            self.assertEqual(len(v),len(out))
            self.assertGreater(rms(out[:r]),.5*rms(v[:r]))
            self.assertLess(rms(out[-r//5:]),rms(v[-r//5:]))
            self.assertIn("tail_status",report)
            self.assertEqual(pcm(a)[1],v)
            with self.assertRaises(ValueError): clean(a,a)

if __name__=="__main__": unittest.main()
