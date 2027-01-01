import copy
import json
from pathlib import Path
import tempfile
import unittest
import wave

from mystery.dialogue_acting import speaker_at, turn_focus, gesture_weight
from mystery.dialogue_performance import delivery
from mystery.dialogue_rehearsal import choose_excerpt, lines, timeline, voice_cast, manual_scene
from mystery.tests.test_independent_narration import tone

class DialogueTests(unittest.TestCase):
    def fixture(self):
        text="सुनिए कृपया अभी ज़रा ध्यान से सुनिए।"
        return dict(genre="mystery",series={"id":"test","part":1,"of":1},
                    cast={"a":{"type":"woman"},"b":{"type":"man"}},
                    shots=[{"scene":{"actors":[{"name":"a"},{"name":"b"}],"fx":["shake"]},
                            "voices":[{"who":"a" if i%2==0 else "b","text":text}]} for i in range(8)])

    def test_exact_dialogue_selection_and_distinct_cast(self):
        story=self.fixture(); old=copy.deepcopy(story)
        excerpt=choose_excerpt(story)
        self.assertIsNotNone(excerpt)
        self.assertEqual(story,old)
        original=lines(story["shots"]); selected=lines(excerpt["shots"])
        self.assertTrue(any(original[i:i+len(selected)]==selected for i in range(len(original))))
        self.assertEqual(excerpt["dialogue_cast"],{"a":"Priya","b":"hm_psi"})
        self.assertTrue(all("shake" not in s["scene"]["fx"] for s in excerpt["shots"]))

    def test_missing_visible_speaker_holds(self):
        story=self.fixture()
        for shot in story["shots"]: shot["scene"]["actors"]=[{"name":"a"}]
        self.assertIsNone(choose_excerpt(story))

    def test_voice_collision_holds(self):
        with self.assertRaisesRegex(ValueError,"CAST_UNAVAILABLE"):
            voice_cast({"a":{"type":"girl"},"b":{"type":"woman"}},[{"who":"a"},{"who":"b"}])

    def test_turn_and_gesture(self):
        clips=[dict(who="a",t=.1,d=2.),dict(who="b",t=2.3,d=.6),dict(who="b",t=3.,d=2.)]
        self.assertEqual(speaker_at(clips,.2),"a")
        self.assertIsNone(speaker_at(clips,2.2))
        self.assertEqual(speaker_at(clips,2.4),"b")
        self.assertEqual(turn_focus(clips,2.4,{"a","b"}),"a")
        self.assertEqual(turn_focus(clips,3.1,{"a","b"}),"b")
        self.assertEqual(gesture_weight(.7,False),0)
        self.assertEqual(gesture_weight(.7,True),.7)

    def test_emotion_is_assigned_to_the_speaker_not_listener(self):
        story=self.fixture()
        for i,(mood,text) in enumerate([("angry","चुप रहो।"),("happy","चिंता मत करो।"),("thinking","सच बताओ?")]):
            shot=story["shots"][i]; who=shot["voices"][0]["who"]
            shot["voices"][0]["text"]=text
            for a in shot["scene"]["actors"]:
                a["mood"]=mood if a["name"]==who else "scared"
        result=delivery(story["shots"][:3])
        self.assertEqual([d.label for d in result],["anger","affection","suspicion"])
        self.assertTrue(all(.85<=d.speed<=.95 and abs(d.gain_db)<=1.5 for d in result))

    def test_measured_timeline_matches_exact_pcm(self):
        story=choose_excerpt(self.fixture())
        with tempfile.TemporaryDirectory() as dest:
            root=Path(dest)
            for i,shot in enumerate(story["shots"],1):
                with wave.open(str(root/f"v{i:02d}_0.wav"),"wb") as w:
                    w.setparams((1,2,24000,0,"NONE","not compressed")); w.writeframes(tone()*3)
            timeline(story,root)
            tl=json.loads((root/"timeline.json").read_text())
            with wave.open(str(root/"mix.wav"),"rb") as w:
                self.assertAlmostEqual(tl[-1]["t1"],w.getnframes()/24000)
                for shot in tl:
                    for clip in shot["clips"]:
                        w.setpos(round(clip["t"]*24000))
                        with wave.open(str(root/clip["f"]),"rb") as source:
                            self.assertEqual(w.readframes(round(clip["d"]*24000)),source.readframes(source.getnframes()))

    def test_manual_private_scene_keeps_exact_lines_and_explicit_direction(self):
        # Synthetic words only; no real draft in the repository.
        text="शब्द एक दो तीन चार पाँच छह सात आठ नौ दस।"
        emotions=("fear","suspicion","anger","affection","shock","whisper")
        raw="\n".join(f"{'a' if i%2==0 else 'b'}|{emotion}|{text}" for i,emotion in enumerate(emotions))
        story=manual_scene(raw)
        self.assertEqual(story["dialogue_cast"],{"a":"Priya","b":"hm_psi"})
        self.assertEqual([v["text"] for v in lines(story["shots"])],[text]*6)
        self.assertEqual([d.label for d in delivery(story["shots"])],list(emotions))
        self.assertEqual(story["shots"][0]["camera"]["on"],["a","b"])
        self.assertTrue(all(not s["scene"]["fx"] for s in story["shots"]))
        self.assertTrue(story["manual_rehearsal"])
        with self.assertRaisesRegex(ValueError,"MANUAL_SCENE_MISSING"):
            manual_scene("")
        with self.assertRaisesRegex(ValueError,"MANUAL_SCENE_INVALID"):
            manual_scene(raw.replace("|anger|","|unknown|"))
