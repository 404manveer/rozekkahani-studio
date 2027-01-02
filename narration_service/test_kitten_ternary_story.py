import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
import wave, struct, math
from narration_service.kitten_ternary_story import direction,generate

class StoryTests(unittest.TestCase):
    def data(self):
        groups=["क ख ग घ।","प्यार से क ख ग।","अचानक क ख ग।","क ख ग घ।"]
        return {"genre":"lesson","groups":groups,"text":" ".join(groups)}
    def test_words_and_supported_emotion(self):
        data=self.data(); beats=direction(data)
        self.assertEqual(" ".join(text for _,text in beats),data["text"])
        self.assertEqual([tag for tag,_ in beats],["contemplative","tender","surprised","tender"])
        with self.assertRaisesRegex(ValueError,"WORD_COVERAGE"):
            direction(dict(data,text="क ख ग।"))
    def test_complete_only_and_no_edit(self):
        data=self.data()
        with TemporaryDirectory() as folder:
            root=Path(folder)
            raw=[.2*math.sin(2*math.pi*173.3*i/24000) for i in range(24000)]
            def fake_write(wav,path,gain):
                with wave.open(str(path),"wb") as w:
                    w.setparams((1,2,24000,0,"NONE","not compressed"))
                    w.writeframes(b"".join(struct.pack("<h",round(v*gain*32767)) for v in wav))
            render=Mock(return_value=raw)
            generate(data,root,root,loader=Mock(return_value=object()),render=render,write=fake_write)
            self.assertEqual([c.args[1].split("] ",1)[1] for c in render.call_args_list],data["groups"])
            with wave.open(str(root/"full_story.wav")) as w:
                self.assertAlmostEqual(w.getnframes()/w.getframerate(),4.24,places=2)
        with TemporaryDirectory() as folder:
            root=Path(folder)
            with self.assertRaises(RuntimeError):
                generate(data,root,root,loader=Mock(),render=Mock(side_effect=RuntimeError))
            self.assertFalse((root/"full_story.wav").exists())
