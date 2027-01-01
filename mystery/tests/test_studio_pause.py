"""Pause command contracts: no private database or AI credentials required."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mystery import studio_pause


class OwnerPauseTests(unittest.TestCase):
    @unittest.skipUnless(studio_pause.REVIEW_PAUSED, "owner resumed editorial preparation")
    def test_refill_and_prepare_hold_before_provider_or_database(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("STUDIO_", "CF_", "GEMINI_", "GROQ_", "ANTHROPIC_"))}
        for command in (("mystery.studio", "refill"), ("mystery.studio_preview", "prepare", "--genre", "mystery")):
            with self.subTest(command=command):
                r = subprocess.run([sys.executable, "-m", *command], env=env, capture_output=True, text=True, timeout=30)
                self.assertEqual(r.returncode, 3)
                self.assertEqual(r.stdout.strip(), studio_pause.PAUSE_CODE)

    @unittest.skipUnless(studio_pause.REVIEW_PAUSED, "owner resumed editorial preparation")
    def test_poetry_holds_before_provider_or_database(self):
        with tempfile.TemporaryDirectory() as folder:
            r = subprocess.run([sys.executable, "-m", "mystery.poetry_preview", "prepare", folder], capture_output=True, text=True, timeout=30)
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual((Path(folder)/"failure-code.txt").read_text(), "prepare:"+studio_pause.PAUSE_CODE)

