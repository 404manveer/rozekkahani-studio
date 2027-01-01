"""Offline contracts for private expression direction."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch,Mock
from narration_service.kitten_ternary_audition import prompts, vocoder_cache, MODEL_REVISION, VOCODER_REPO, VOCODER_FILE

class TernaryTests(unittest.TestCase):
    def test_native_tags_preserve_exact_words(self):
        text="क ख ग घ।"
        story={"manual_rehearsal":True,"shots":[{"voices":[{"emotion":e,"text":text}]} for e in ("anger","affection")]}
        self.assertEqual(prompts(story),[("anger","[angry] "+text),("affection","[tender] "+text)])
        self.assertFalse(prompts(story)[0][1].startswith("[stern]"))
        with self.assertRaisesRegex(ValueError,"OWNER_SCENE_REQUIRED"):
            prompts(dict(story,manual_rehearsal=False))
        story["shots"][0]["voices"][0]["text"]="क [sad] घ।"
        with self.assertRaisesRegex(ValueError,"INVALID_DIALOGUE_MARKUP"):
            prompts(story)

    def test_vocoder_is_cached_online_and_reused_offline(self):
        import sys
        with TemporaryDirectory() as folder:
            root=Path(folder)
            asset=root/"asset.safetensors"
            asset.write_bytes(b"test")
            fetch=Mock(return_value=str(asset))
            with patch.dict(sys.modules,{"huggingface_hub":SimpleNamespace(hf_hub_download=fetch)}):
                self.assertEqual(vocoder_cache(root,offline=False), asset)
                self.assertEqual(vocoder_cache(root,offline=True), asset)
            for call in fetch.call_args_list:
                self.assertEqual(call.kwargs["repo_id"],VOCODER_REPO)
                self.assertEqual(call.kwargs["filename"],VOCODER_FILE)
                self.assertEqual(call.kwargs["cache_dir"],str(root/"hub-cache"))
                self.assertIs(call.kwargs["token"],False)
            self.assertFalse(fetch.call_args_list[0].kwargs["local_files_only"])
            self.assertTrue(fetch.call_args_list[1].kwargs["local_files_only"])
