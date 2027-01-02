import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
import wave, struct, math
from narration_service.kitten_ternary_story import direction,generate,performance,SOFT_GAIN,MAX_STRESSES,mark_stress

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

    def test_expression_keeps_exact_words_and_is_bounded(self):
        # Cue tests are lexical fixtures, not stored story scripts.
        beats=[("surprised","अचानक क घ।")]*5+[("tender","प्यार से क घ।")]
        result=performance(beats)
        self.assertEqual(sum("(((" in x[1] for x in result),MAX_STRESSES)
        for (tag,text),(actual,marked,gain) in zip(beats,result):
            self.assertEqual(tag,actual)
            self.assertEqual(text,marked.replace("(((","").replace(")))",""))
            self.assertEqual(gain,SOFT_GAIN if tag=="tender" else 1)
        self.assertEqual(mark_stress("अचानकपन"),"अचानकपन")
        self.assertEqual(mark_stress("क, अचानक!"),"क, (((अचानक)))!")
        self.assertEqual(performance([("tender","अचानक प्यार से")])[0][1],"अचानक प्यार से")

    def test_refined_generation_preserves_unchanged_beats_and_softens_only_tender(self):
        data=self.data()
        with TemporaryDirectory() as folder:
            root=Path(folder)
            raw=[.2*math.sin(2*math.pi*173.3*i/24000) for i in range(24000)]
            def fake_write(wav,path,gain):
                with wave.open(str(path),"wb") as w:
                    w.setparams((1,2,24000,0,"NONE","not compressed"))
                    w.writeframes(b"".join(struct.pack("<h",round(v*gain*32767)) for v in wav))
            render=Mock(return_value=raw)
            write=Mock(side_effect=fake_write)
            generate(data,root,root,loader=Mock(return_value=object()),render=render,write=write,refine=True)
            self.assertTrue((root/"full_story.wav").exists())
            self.assertEqual(render.call_args_list[0].args[1],"[contemplative] "+data["groups"][0])
            self.assertEqual(render.call_args_list[2].args[1],"[surprised] "+data["groups"][2].replace("अचानक","(((अचानक)))"))
            self.assertAlmostEqual(max(write.call_args_list[1].args[0]),max(raw)*SOFT_GAIN)
            self.assertEqual(write.call_args_list[0].args[0],raw)
            self.assertEqual(len({c.args[2] for c in write.call_args_list}),1)
