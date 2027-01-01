import tempfile
import json
import os
from types import SimpleNamespace
from unittest.mock import Mock, patch
import unittest
from pathlib import Path
from mystery.poetry_preview import art, validate, normalize, patch_poem, prepare, failure_code, Hold, owner_poem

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

    def test_caption_metadata_does_not_change_words(self):
        text="क ख ग घ ङ च छ ज झ ञ ट ठ।"
        draft={"title":"क","stanzas":[{"text":text,"emphasis":"ठ"}]*4}
        normalized=validate(normalize(draft))
        self.assertEqual(normalized["stanzas"][0]["text"],text)
        self.assertEqual(normalized["stanzas"][0]["emphasis"],"ठ।")

    def test_targeted_editor_patch_preserves_other_stanzas(self):
        stanza={"text":"क ख ग घ ङ च छ ज झ ञ ट ठ","emphasis":"क"}
        draft={"title":"क","stanzas":[stanza]*4}
        revised=patch_poem(draft,{"patches":[{"index":2,"text":stanza["text"]+" ड","emphasis":"ड"}]})
        self.assertEqual(revised["stanzas"][0],draft["stanzas"][0])
        self.assertEqual(revised["stanzas"][2:],draft["stanzas"][2:])
        self.assertNotEqual(revised["stanzas"][1],draft["stanzas"][1])
        with self.assertRaises(Hold):
            patch_poem(draft,{"patches":[{"index":9,"text":"क","emphasis":"क"}]})

    def test_existing_rejected_draft_repaired_and_same_editor_rechecks(self):
        stanza={"text":"क ख ग घ ङ च छ ज झ ञ ट ठ","emphasis":"क"}
        draft={"title":"क","stanzas":[stanza]*4}
        state={"status":"rejected","poem":draft,"writer":"gemini","model":"gemini","reviewer":"groq","review_reason":"fixture"}
        store=Mock()
        store.lease.return_value=True
        store.get.return_value=json.dumps(state)
        ai=Mock()
        ai.why_not.return_value=""
        ai.ask.side_effect=[SimpleNamespace(data={"patches":[{"index":2,"text":stanza["text"]+" ड","emphasis":"ड"}]},provider="gemini",model="gemini"),
                            SimpleNamespace(data={"approved":True,"reason":"fixture"},provider="groq",model="llama")]
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"STUDIO_D1_ID":"fixture","STUDIO_D1_TOKEN":"fixture","STUDIO_FREE_ONLY_CONFIRMED":"yes"}),patch("mystery.poetry_preview.connect",return_value=store),patch("mystery.poetry_preview.Providers",return_value=ai):
            prepare(Path(d))
            saved=json.loads(store.set.call_args.args[1])
            self.assertEqual(saved["status"],"approved")
            self.assertEqual(saved["previous_poem"],draft)
            self.assertEqual([c.args[0] for c in ai.ask.call_args_list],["gemini","groq"])
            self.assertTrue((Path(d)/"voice.json").exists())

    def test_failure_code_does_not_log_private_text(self):
        self.assertEqual(failure_code(Hold("POEM_STANZA")),"POEM_STANZA")
        self.assertEqual(failure_code(Hold("private content")),"Hold")

    def test_owner_retry_after_exhausted_repair_is_exactly_two_stanzas(self):
        stanza={"text":"क ख ग घ ङ च छ ज झ ञ ट ठ","emphasis":"क"}
        draft={"title":"क","stanzas":[stanza]*4}
        state={"status":"rejected","poem":draft,"writer":"gemini","model":"gemini","reviewer":"groq","review_reason":"fixture","editor_patch_attempted":True}
        store=Mock()
        store.lease.return_value=True
        store.get.return_value=json.dumps(state)
        ai=Mock()
        ai.why_not.return_value=""
        patches={"patches":[{"index":1,"text":stanza["text"]+" ड","emphasis":"ड"},{"index":3,"text":stanza["text"]+" ढ","emphasis":"ढ"}]}
        ai.ask.side_effect=[SimpleNamespace(data=patches,provider="gemini",model="gemini"),SimpleNamespace(data={"approved":True,"reason":"fixture"},provider="groq",model="llama")]
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"STUDIO_D1_ID":"fixture","STUDIO_D1_TOKEN":"fixture","STUDIO_FREE_ONLY_CONFIRMED":"yes","POETRY_OWNER_REPAIR":"yes"}),patch("mystery.poetry_preview.connect",return_value=store),patch("mystery.poetry_preview.Providers",return_value=ai):
            prepare(Path(d))
            saved=json.loads(store.set.call_args.args[1])
            self.assertTrue(saved["owner_patch_attempted"])
            self.assertEqual(saved["status"],"approved")
            self.assertEqual(saved["before_owner_patch"]["poem"],draft)
            self.assertEqual(saved["poem"]["stanzas"][1],draft["stanzas"][1])
            self.assertEqual(saved["poem"]["stanzas"][3],draft["stanzas"][3])
            self.assertEqual([c.args[0] for c in ai.ask.call_args_list],["gemini","groq"])
        with self.assertRaises(Hold):
            patch_poem(draft,{"patches":[patches["patches"][0]]},required_indexes={1,3})

    def test_owner_repair_cannot_repeat(self):
        stanza={"text":"क ख ग घ ङ च छ ज झ ञ ट ठ","emphasis":"क"}
        state={"status":"rejected","poem":{"title":"क","stanzas":[stanza]*4},"writer":"gemini","model":"gemini","reviewer":"groq","review_reason":"fixture","editor_patch_attempted":True,"owner_patch_attempted":True}
        store=Mock()
        store.lease.return_value=True
        store.get.return_value=json.dumps(state)
        ai=Mock()
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"STUDIO_D1_ID":"fixture","STUDIO_D1_TOKEN":"fixture","STUDIO_FREE_ONLY_CONFIRMED":"yes","POETRY_OWNER_REPAIR":"yes"}),patch("mystery.poetry_preview.connect",return_value=store),patch("mystery.poetry_preview.Providers",return_value=ai):
            with self.assertRaisesRegex(Hold,"EDITOR_REJECTED"):
                prepare(Path(d))
            ai.ask.assert_not_called()

    def test_final_repair_only_opening(self):
        stanza={"text":"क ख ग घ ङ च छ ज झ ञ ट ठ","emphasis":"क"}
        draft={"title":"क","stanzas":[stanza]*4}
        state={"status":"rejected","poem":draft,"writer":"gemini","model":"gemini","reviewer":"groq","review_reason":"fixture","editor_patch_attempted":True,"owner_patch_attempted":True}
        store=Mock()
        store.lease.return_value=True
        store.get.return_value=json.dumps(state)
        ai=Mock()
        ai.why_not.return_value=""
        ai.ask.side_effect=[SimpleNamespace(data={"patches":[{"index":1,"text":stanza["text"]+" ड","emphasis":"ड"}]},provider="gemini",model="gemini"),SimpleNamespace(data={"approved":True,"reason":"fixture"},provider="groq",model="llama")]
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"STUDIO_D1_ID":"fixture","STUDIO_D1_TOKEN":"fixture","STUDIO_FREE_ONLY_CONFIRMED":"yes","POETRY_FINAL_REPAIR":"yes"}),patch("mystery.poetry_preview.connect",return_value=store),patch("mystery.poetry_preview.Providers",return_value=ai):
            prepare(Path(d))
            saved=json.loads(store.set.call_args.args[1])
            self.assertTrue(saved["final_patch_attempted"])
            self.assertEqual(saved["status"],"approved")
            self.assertEqual(saved["poem"]["stanzas"][1:],draft["stanzas"][1:])
            self.assertEqual([c.args[0] for c in ai.ask.call_args_list],["gemini","groq"])

    def test_owner_selection_uses_no_writer_and_preserves_words(self):
        stanza="क ख ग घ ङ च छ ज झ ञ ट ठ।"
        raw="क\n\n"+"\n\n".join([stanza]*4)
        expected=owner_poem(raw)
        store=Mock()
        store.lease.return_value=True
        store.get.return_value=None
        ai=Mock()
        ai.why_not.return_value=""
        ai.ask.return_value=SimpleNamespace(data={"approved":True,"reason":"fixture"},provider="groq",model="llama")
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"STUDIO_D1_ID":"fixture","STUDIO_D1_TOKEN":"fixture","STUDIO_FREE_ONLY_CONFIRMED":"yes","POETRY_OWNER_TEXT_REQUIRED":"yes","STUDIO_OWNER_POETRY":raw}),patch("mystery.poetry_preview.connect",return_value=store),patch("mystery.poetry_preview.Providers",return_value=ai):
            prepare(Path(d))
            saved=json.loads(store.set.call_args.args[1])
            self.assertEqual(saved["poem"],expected)
            self.assertEqual(saved["status"],"approved")
            ai.ask.assert_called_once()
            self.assertIn(ai.ask.call_args.args[0],("claude","groq","cloudflare"))
            self.assertEqual(json.loads((Path(d)/"poem.json").read_text()),expected)


    def test_owner_windows_layout_preserves_words(self):
        line="क ख ग घ ङ च छ ज झ ञ ट ठ।"
        original="क\n\n"+"\n\n".join([line]*4)
        expected=owner_poem(original)
        for raw in (original.replace("\n","\r\n"), "\ufeff"+original.replace("\n","\r"),
                    original.replace("\n\n","\n"), "क\n"+" ".join([line]*4)):
            self.assertEqual(owner_poem(raw),expected)
        with self.assertRaisesRegex(Hold,"OWNER_TEXT_TITLE"):
            owner_poem("????????")
