import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import Mock
import wave
from narration_service.audition.ananya_preview import select_story, shorten_zero_gaps, generate

RATE=8000
def pcm(path, values):
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,RATE,0,"NONE","not compressed"))
        w.writeframes(struct.pack("<"+"h"*len(values),*values))

class AnanyaTests(unittest.TestCase):
    def test_exact_words_and_one_complete_story(self):
        reader=Mock()
        text="क ख ग। "*40
        reader.find.return_value=[
            {"genre":"motivation","id":"serial","parts":[{"text":text},{"text":text}]},
            {"genre":"lesson","id":"single","parts":[{"text":text}]}
        ]
        verify=Mock()
        result=select_story(reader,verify)
        self.assertEqual(" ".join(result["groups"]),text.strip())
        verify.assert_called_once_with(reader,"single",1,"morning")
    def test_internal_silence_only_and_no_speech_changes(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.wav"
            a=[1000,-1000]*800; b=[500,-500]*800
            quiet=[17]*RATE*2
            pcm(p,a+[0]*RATE*2+b+quiet+a)
            removed=shorten_zero_gaps(p)
            self.assertAlmostEqual(removed,.75)
            with wave.open(str(p),"rb") as w:
                values=[x[0] for x in struct.iter_unpack("<h",w.readframes(w.getnframes()))]
            self.assertEqual(values,a+[0]*int(RATE*1.25)+b+quiet+a)
    def test_generate_both_versions_once_per_beat(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            src=root/"source.json"
            src.write_text(json.dumps({"genre":"lesson","text":"क ख। ग घ।","groups":["क ख।","ग घ।"]}),encoding="utf8")
            backend=Mock()
            def synthesize(sample,path,reference):
                self.assertIsNone(reference)
                pcm(path,[1000,-1000]*4000+[0]*RATE*2+[1000,-1000]*4000)
            backend.synthesize.side_effect=synthesize
            generate(backend,src,root/"out","fixture")
            self.assertEqual(backend.synthesize.call_count,2)
            report=json.loads((root/"out/manifest.json").read_text())
            self.assertEqual(report["voice"],"Ananya")
            self.assertEqual(report["speed"],.90)
            self.assertEqual(report["seconds_silence_removed"],1.5)
            self.assertLess(report["duration_seconds"],report["original_duration_seconds"])
            self.assertTrue((root/"out/original.wav").is_file())
            self.assertTrue((root/"out/connected.wav").is_file())
