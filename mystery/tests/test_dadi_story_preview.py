import unittest
import array
import shutil
import tempfile
import math
from pathlib import Path
from mystery.dadi_story_preview import spoken_groups, summarize_asr, MAX_CHARS, MAX_GROUPS, clean_beat, performance_profile
from mystery.dadi_voice_preview import ReferenceError, PROFILES

class FullNarrationTests(unittest.TestCase):
    def test_preserve_every_word_and_punctuation(self):
        lines=["पहला वाक्य। " * 15,"दूसरा वाक्य! " * 8,"ठीक है।"]
        chunks=spoken_groups(lines)
        self.assertEqual(" ".join(chunks)," ".join(" ".join(lines).split()))
        self.assertTrue(all(len(s)<=MAX_CHARS for s in chunks))
        self.assertTrue(all(s.endswith(("।","!")) for s in chunks))

    @unittest.skipUnless(shutil.which("ffmpeg"),"ffmpeg needed")
    def test_cleaned_beat_is_same_duration_used_for_verification(self):
        from mystery.narration_cleanup import write_pcm, pcm
        from mystery.connected_voice_preview import concatenate
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            r=24000
            data=array.array("h",(round(2400*math.sin(2*math.pi*220*i/r))
                                  for i in range(r)))
            data.extend([20]*(r//2))
            raw=root/"raw.wav"
            beat=root/"beat.wav"
            write_pcm(raw,r,data)
            clean_beat(raw,beat)
            self.assertEqual(len(pcm(beat)[1]),len(data))
            self.assertEqual(pcm(raw)[1],data)
            spans=concatenate([beat],root/"full.wav")
            self.assertEqual(spans[-1]["end"],1.5)
            self.assertEqual(pcm(beat),pcm(root/"full.wav"))

    def test_enhanced_performance_bounded_and_original_unchanged(self):
        self.assertEqual(performance_profile("?",0,2,"B"),PROFILES["B"])
        for text,index in [("?",0),("!",0),(".",1),(".",0)]:
            p=performance_profile(text,index,2,"B-plus")
            self.assertGreaterEqual(p["tempo"],.84)
            self.assertLessEqual(p["tempo"],.86)
            self.assertGreaterEqual(p["exaggeration"],.60)
            self.assertLessEqual(p["exaggeration"],.67)
        self.assertNotEqual(performance_profile("?",0,2,"B-plus"),performance_profile(".",0,2,"B-plus"))
        self.assertEqual(PROFILES["B"]["tempo"],.86)
        with self.assertRaises(ReferenceError):
            performance_profile(".",0,2,"unknown")

    def test_reject_unbounded_input(self):
        for lines in [[],[" "],["अ"*161],["शब्द। "*2000]]:
            with self.assertRaises(ReferenceError):
                spoken_groups(lines)

    def test_flag_possible_missing_words(self):
        r={"checks":[{"expected":"पहला वाक्य","recognized":"पहला वाक्य","possible_differences":[]},
            {"expected":"पहला वाक्य","recognized":"","possible_differences":[]}],
            "limitation":"Advisory."}
        self.assertEqual(summarize_asr(r)["possible_coverage_issue_beats"],[2])
        self.assertEqual(r["status"],"ASR_REVIEW_REQUIRED")

    def test_matched_words_still_require_owner(self):
        r={"checks":[{"expected":"ठीक है","recognized":"ठीक है","possible_differences":[]}],
           "limitation":"Advisory."}
        self.assertEqual(summarize_asr(r)["status"],"OWNER_LISTENING_REQUIRED")

if __name__=="__main__": unittest.main()
