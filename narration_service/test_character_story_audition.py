import math
import struct
import unittest
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from narration_service.character_story_audition import parse_story,generate,CAST

class CharacterStoryTests(unittest.TestCase):
    def fixture(self):
        # Non-story token fixture. No user narrative is stored in Git.
        roles=["narrator","a","b","a","b","narrator","a","b","a","b","narrator"]
        moods=["calm","suspicion","fear","urgent","affection","surprise","urgent","calm","anger","affection","warm"]
        return "\n".join(f"{who}|{mood}|"+("क ख ग घ च छ ज झ ट ठ।") for who,mood in zip(roles,moods))
    def test_coverage_and_distinct_cast(self):
        raw=self.fixture()
        turns=parse_story(raw)
        self.assertEqual(len(turns),11)
        self.assertEqual([t["text"] for t in turns],[line.split("|")[2] for line in raw.splitlines()])
        self.assertEqual(len(set(CAST.values())),3)
        for bad in ("",raw.replace("b|","a|"),raw.replace("fear|","bad|"),raw.replace("क ख","[angry] क ख")):
            with self.assertRaises(ValueError): parse_story(bad)
    def test_complete_mix_speakers_and_global_gain(self):
        turns=parse_story(self.fixture())
        with TemporaryDirectory() as folder:
            root=Path(folder)
            audio=[.2*math.sin(2*math.pi*173.3*i/24000) for i in range(72000)]
            narrator=Mock(return_value=audio)
            actor=Mock(return_value=audio)
            def fake_write(wav,path,gain):
                with wave.open(str(path),"wb") as w:
                    w.setparams((1,2,24000,0,"NONE","not compressed"))
                    w.writeframes(b"".join(struct.pack("<h",round(v*gain*32767)) for v in wav))
            writer=Mock(side_effect=fake_write)
            generate(turns,root,root,narrator_loader=Mock(),narrator_render=narrator,
                     character_loader=Mock(),character_render=actor,write=writer)
            self.assertTrue((root/"character_story.wav").is_file())
            self.assertEqual(narrator.call_count,3)
            self.assertEqual(actor.call_count,8)
            self.assertEqual([c.args[1] for c in actor.call_args_list],[t for t in turns if t["who"]!="narrator"])
            self.assertEqual(len({c.args[2] for c in writer.call_args_list}),1)
            self.assertEqual(writer.call_count,len(turns))
    def test_failed_turn_never_delivers_partial(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            with self.assertRaises(RuntimeError):
                generate(parse_story(self.fixture()),root,root,narrator_loader=Mock(),
                         narrator_render=Mock(side_effect=RuntimeError))
            self.assertFalse((root/"character_story.wav").exists())

    def test_recognized_copy_wrappers_and_safe_row_diagnostics(self):
        raw=self.fixture()
        wrapped="```powershell\n@'\n"+raw+"\n'@ | gh secret set STUDIO_DIALOGUE_STORY --repo 404manveer/rozekkahani-studio\n```"
        self.assertEqual(parse_story(wrapped),parse_story(raw))
        with self.assertRaisesRegex(ValueError,"MANUAL_ROW_FIELDS_1_1"):
            parse_story("bad wrapper\n"+raw)
        with self.assertRaisesRegex(ValueError,"MANUAL_ROW_FIELDS_2_2"):
            parse_story(raw.replace("a|suspicion|","a|",1))
        with self.assertRaisesRegex(ValueError,"MANUAL_ROW_LABEL_OR_TEXT_2"):
            parse_story(raw.replace("a|suspicion|","a|unknown|",1))

    def test_alternate_covers_only_b_turns(self):
        turns=parse_story(self.fixture())
        with TemporaryDirectory() as folder:
            root=Path(folder)
            with self.assertRaisesRegex(ValueError,"ALTERNATE_TURN_COVERAGE"):
                generate(turns,root,root,alternate_b={})
            audio=[.2*math.sin(2*math.pi*173.3*i/24000) for i in range(72000)]
            actor=Mock(return_value=audio)
            def fake_write(wav,path,gain):
                with wave.open(str(path),"wb") as w:
                    w.setparams((1,2,24000,0,"NONE","not compressed"))
                    w.writeframes(b"".join(struct.pack("<h",round(v*gain*32767)) for v in wav))
            alternate={i:audio for i,t in enumerate(turns) if t["who"]=="b"}
            generate(turns,root,root,narrator_loader=Mock(),narrator_render=Mock(return_value=audio),
                     character_loader=Mock(),character_render=actor,write=fake_write,alternate_b=alternate)
            self.assertEqual([c.args[1] for c in actor.call_args_list],[t for t in turns if t["who"]=="a"])
            self.assertTrue((root/"character_story.wav").is_file())
