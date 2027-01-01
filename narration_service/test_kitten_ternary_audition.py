"""Offline contracts for private expression direction."""
import unittest
from narration_service.kitten_ternary_audition import prompts

class TernaryTests(unittest.TestCase):
    def test_native_tags_preserve_exact_words(self):
        text="क ख ग घ।"
        story={"manual_rehearsal":True,"shots":[{"voices":[{"emotion":e,"text":text}]} for e in ("anger","affection")]}
        self.assertEqual(prompts(story),[("anger","[angry] "+text),("affection","[tender] "+text)])
        self.assertFalse(prompts(story)[0][1].startswith("[stern]"))
        with self.assertRaisesRegex(ValueError,"OWNER_SCENE_REQUIRED"):
            prompts(dict(story,manual_rehearsal=False))
        story["shots"][0]["voices"][0]["text"]="क [sad] घ।"
        with self.assertRaisesRegex(ValueError,"INVALID_DIALOGUE_MARKUP"):
            prompts(story)
