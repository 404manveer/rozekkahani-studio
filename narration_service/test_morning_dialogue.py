import json
from pathlib import Path
import tempfile
import unittest
import wave

from narration_service.morning_dialogue import prepare, attach, decode_private_json
from narration_service.character_story_audition import CAST, ALTERNATE_B

def fixture():
    # Non-narrative repeated Hindi tokens only; no saved stories.
    return dict(title="परीक्षण सामग्री",genre="motivation",caption="परीक्षण सामग्री",
                cast={"a":{"name":"Alpha","description":"Placeholder identity description for speaker Alpha"},
                      "b":{"name":"Beta","description":"Placeholder identity description for speaker Beta"}},
                turns=[dict(who=who,mood="calm",text="यह केवल परीक्षण के लिए इस्तेमाल किए गए शब्द हैं।",
                            cast=["a","b"],visual="Medium shot, placeholder testing scene")
                       for who in ("narrator","a","b","a","b","a","b","narrator")])

class MorningDialogueTests(unittest.TestCase):
    def test_exact_words_audio_and_no_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory); f=p/"input"; out=p/"out"
            d=fixture(); turns=prepare(json.dumps(d),f)
            self.assertEqual([x["text"] for x in turns],[x["text"] for x in d["turns"]])
            self.assertIn("HOOK_IN_NARRATION: yes",(f/"story.txt").read_text())
            timing=[]
            for i,t in enumerate(turns):
                with wave.open(str(f/f"turn_{i+1:02d}.wav"),"wb") as w:
                    w.setparams((1,2,24000,0,"NONE","not compressed"))
                    w.writeframes(b"\x00\x04"*24000)
                timing.append(dict(who=t["who"],mood=t["mood"],start=i,end=i+1))
            (f/"timing.json").write_text(json.dumps(dict(voices=dict(CAST,b=ALTERNATE_B),turns=timing)))
            attach(f,out)
            story=json.loads((out/"story.json").read_text())
            self.assertEqual(story["tts"],"none")
            self.assertEqual(story["speed"],1.0)
            self.assertEqual(story["motion_style"],"anchored-v1")
            self.assertEqual([s["text"] for s in story["shots"]],[t["text"] for t in turns])
            self.assertTrue(all((out/s["audio"]).is_file() for s in story["shots"]))
            timing[1]["who"]="b"
            (f/"timing.json").write_text(json.dumps(dict(voices=dict(CAST,b=ALTERNATE_B),turns=timing)))
            with self.assertRaisesRegex(ValueError,"MORNING_DIALOGUE_TIMELINE"): attach(f,out)

    def test_mobile_wrappers_preserve_data(self):
        source=fixture()
        raw=json.dumps(source,ensure_ascii=False)
        for supplied in (" \ufeff "+raw,"\x60\x60\x60json\n"+raw+"\n\x60\x60\x60",json.dumps(raw)):
            self.assertEqual(decode_private_json(supplied),source)
        with self.assertRaisesRegex(ValueError,"MORNING_DIALOGUE_JSON_LINE_1_COLUMN_"):
            decode_private_json("invalid")
    def test_speaker_must_be_visible(self):
        d=fixture(); d["turns"][1]["cast"]=["b"]
        with tempfile.TemporaryDirectory() as p:
            with self.assertRaisesRegex(ValueError,"MORNING_DIALOGUE_VISIBLE_SPEAKER"): prepare(json.dumps(d),Path(p))

if __name__=="__main__": unittest.main()
