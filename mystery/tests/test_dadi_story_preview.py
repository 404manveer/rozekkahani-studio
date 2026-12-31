import unittest
from mystery.dadi_story_preview import spoken_groups, summarize_asr, MAX_CHARS, MAX_GROUPS
from mystery.dadi_voice_preview import ReferenceError

class FullNarrationTests(unittest.TestCase):
    def test_preserve_every_word_and_punctuation(self):
        lines=["पहला वाक्य। " * 15,"दूसरा वाक्य! " * 8,"ठीक है।"]
        chunks=spoken_groups(lines)
        self.assertEqual(" ".join(chunks)," ".join(" ".join(lines).split()))
        self.assertTrue(all(len(s)<=MAX_CHARS for s in chunks))
        self.assertTrue(all(s.endswith(("।","!")) for s in chunks))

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
