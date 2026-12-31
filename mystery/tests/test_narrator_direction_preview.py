import unittest
from mystery.narrator_direction_preview import PROFILES, excerpt, style_key

class DirectionTests(unittest.TestCase):
    def test_same_words_and_complete_thought(self):
        lines = ["पहला वाक्य पूरा है।", "दूसरा वाक्य भी पूरा है।", "तीसरा वाक्य " * 40]
        result=excerpt(lines)
        self.assertEqual(result, "पहला वाक्य पूरा है। दूसरा वाक्य भी पूरा है।")
        self.assertTrue(" ".join(" ".join(lines).split()).startswith(result))
        self.assertLessEqual(len(result),220)

    def test_profiles_are_bounded_and_keys_distinct(self):
        self.assertEqual(set(PROFILES),set("ABCD"))
        self.assertEqual(len({style_key(p) for p in PROFILES.values()}),4)
        for p in PROFILES.values():
            self.assertTrue(.8<=p["tempo"]<=.9)
            self.assertTrue(.5<=p["exaggeration"]<=.8)
            self.assertTrue(.25<=p["cfg"]<=.5)

if __name__=="__main__": unittest.main()
