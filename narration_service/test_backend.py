import struct
import tempfile
import unittest
import wave
from pathlib import Path
from narration_service.backend import Narrator, check_audio, validate_text


class Fake:
    def __init__(self, amplitude=800):
        self.calls = []
        self.amplitude = amplitude
    def generate(self, text, mode, path):
        self.calls.append((text, mode))
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(struct.pack("<h", self.amplitude)*24000)


class Tests(unittest.TestCase):
    def test_exact_words_and_styles(self):
        with tempfile.TemporaryDirectory() as d:
            b = Fake()
            n = Narrator(b)
            for mode in ("warm","suspense"):
                path = Path(d)/f"{mode}.wav"
                r = n.synthesize("कृपया सुनिए।",mode,path)
                self.assertEqual(r.seconds, 1)
                self.assertEqual(check_audio(path),1)
            self.assertEqual(b.calls,[("कृपया सुनिए।","warm"),("कृपया सुनिए।","suspense")])

    def test_reject_invalid(self):
        for text, mode in [("","warm"),("hello","warm"),("क"*221,"warm"),("क","unknown")]:
            with self.assertRaises(ValueError):
                validate_text(text,mode)

    def test_silence_does_not_publish_partial_output(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"bad.wav"
            with self.assertRaises(ValueError):
                Narrator(Fake(0)).synthesize("कृपया सुनिए।","warm",p)
            self.assertFalse(p.exists())
            self.assertEqual(list(Path(d).iterdir()),[])


if __name__ == "__main__":
    unittest.main()
