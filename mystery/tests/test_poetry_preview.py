import tempfile
import unittest
from pathlib import Path
from mystery.poetry_preview import art, validate, Hold

class PoetryContract(unittest.TestCase):
    def test_shape_and_layout(self):
        # Glyph fixture, not prose or a sample story.
        stanza={"text":"क ख ग घ ङ च छ ज झ ञ ट ठ", "emphasis":"क"}
        draft={"title":"क", "stanzas":[stanza]*4}
        self.assertEqual(validate(draft),draft)
        with tempfile.TemporaryDirectory() as d:
            art(Path(d),stanza,.5)
            self.assertTrue((Path(d)/"caption.png").is_file())
    def test_rejects_nonmatching_word(self):
        with self.assertRaises(Hold):
            validate({"title":"क","stanzas":[{"text":"क ख","emphasis":"ग"}]*4})
    def test_rejects_other_script(self):
        with self.assertRaises(Hold):
            validate({"title":"test","stanzas":[]})
