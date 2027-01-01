import json
from pathlib import Path
import tempfile
import unittest
import wave
from unittest.mock import Mock
from narration_service.audition.contracts import Sample
from narration_service.audition.source import paragraphs, write_source, load_source, select_from_store, ApprovedStoryReader
from narration_service.audition.runner import execute

# Structural glyph fixtures, not publishable stories.
A="क "*28+"क।"
B="ख "*80+"ख।"
C="ग "*80+"ग।"

class FakeBackend:
    name="fixture"
    reference_mode="design"
    style_control=True
    def synthesize(self,sample,output,reference):
        if reference is not None:
            assert reference.wav.is_file()
        with wave.open(str(output),"wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"\xe8\x03\x18\xfc"*8000)

class AuditionTests(unittest.TestCase):
    def test_excerpt_preserves_words(self):
        text=" ".join((A,B,C))
        self.assertEqual(" ".join(paragraphs(text)),text)
        self.assertTrue(all(len(x)<=220 for x in paragraphs(text)))
    def test_no_unapproved_genre_or_story_writes(self):
        store=Mock()
        store.find.return_value=[{"id":"fixture","genre":"motivation","parts":[{"text":" ".join((A,B,C))}]}]
        verify=Mock(return_value={})
        anchor,samples=select_from_store(store,verify)
        self.assertEqual([s.style for s in samples],["motivation"])
        self.assertNotEqual(anchor.text,samples[0].text)
        verify.assert_called_once()
        store.save.assert_not_called()
    def test_separate_reference_target_and_private_report(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"source.json"
            write_source(source,Sample("motivation",A),[Sample("mystery",B)])
            self.assertEqual(load_source(source)[1][0].text,B)
            report=execute(FakeBackend(),root,source,"fixture","cpu")
            self.assertEqual(report["status"],"OWNER_LISTENING_REQUIRED")
            self.assertEqual(report["checks"][0]["text"],B)
            self.assertTrue((root/"new-synthetic-reference.wav").is_file())
            self.assertTrue((root/"fixture/mystery.wav").is_file())
    def test_reference_is_not_target(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,"REFERENCE_EQUALS_TARGET"):
                write_source(Path(d)/"x",Sample("motivation",A),[Sample("motivation",A)])
    def test_missing_reference_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"source.json"
            write_source(source,Sample("motivation",A),[Sample("horror",B)])
            backend=FakeBackend()
            backend.reference_mode="clone"
            with self.assertRaisesRegex(ValueError,"NEW_REFERENCE_REQUIRED"):
                execute(backend,root,source,"fixture","cpu")
    def test_failed_clip_is_never_deliverable(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"source.json"
            write_source(source,Sample("motivation",A),[Sample("mystery",B)])
            backend=FakeBackend()
            original=backend.synthesize
            def fail(sample,output,reference):
                if reference:
                    output.write_bytes(b"invalid")
                else:
                    original(sample,output,reference)
            backend.synthesize=fail
            report=execute(backend,root,source,"fixture","cpu")
            self.assertEqual(report["status"],"NO_VALID_AUDIO")
            self.assertFalse((root/"fixture/mystery.wav").exists())

    def test_preset_does_not_require_or_use_reference(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"source.json"
            write_source(source,Sample("motivation",A),[Sample("mystery",B)])
            backend=FakeBackend()
            backend.reference_mode="preset"
            original=backend.synthesize
            def assert_no_reference(sample,path,reference):
                self.assertIsNone(reference)
                original(sample,path,reference)
            backend.synthesize=assert_no_reference
            report=execute(backend,root,source,"fixture","cpu")
            self.assertEqual(report["status"],"OWNER_LISTENING_REQUIRED")
            self.assertEqual((root/"reference-origin.txt").read_text(),"fixture")

    def test_reader_executes_only_selects(self):
        db=Mock()
        db.run.return_value=([],0)
        reader=ApprovedStoryReader(db)
        self.assertEqual(reader.find("ready"),[])
        self.assertIsNone(reader.load("fixture"))
        self.assertTrue(all(call.args[0].startswith("SELECT ") for call in db.run.call_args_list))
        with self.assertRaisesRegex(ValueError,"APPROVED_ONLY"):
            reader.find("working")
