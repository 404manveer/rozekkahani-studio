import tempfile
import unittest
from pathlib import Path
import wave
from mystery.studio_store import SQLite, statements
from narration_service.morning_checkpoint import Cache, TTL

class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.db=SQLite(":memory:")
        migration=Path("mystery/studio_migrations/0006_morning_preview.sql")
        for sql in statements(migration): self.db.run(sql)
        self.now=100000
        self.cache=Cache(self.db,lambda:self.now)

    def test_audio_roundtrip_and_expiry(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp); a=p/"original"; a.mkdir()
            name="turn_01.wav"
            with wave.open(str(a/name),"wb") as w:
                w.setparams((1,2,24000,0,"NONE","not compressed"))
                w.writeframes(b"\x00\x04"*24000)
            self.cache.save("audio","k",a,[name])
            self.assertTrue(self.cache.restore("audio","k",p/"restored",[name]))
            self.assertEqual((a/name).read_bytes(),(p/"restored"/name).read_bytes())
            self.now+=TTL+1
            self.assertFalse(self.cache.restore("audio","k",p/"expired",[name]))
            self.cache.save("audio","k",a,[name])
            self.assertTrue(self.cache.restore("audio","k",p/"fresh",[name]))

    def test_corrupt_partial_not_restored(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp); a=p/"original"; a.mkdir()
            name="scene_01.jpg"; (a/name).write_bytes(b"\xff\xd8"+b"0"*50000+b"\xff\xd9")
            self.cache.save("pictures","k",a,[name])
            self.db.run("DELETE FROM morning_preview_chunks WHERE idx=1")
            with self.assertRaisesRegex(ValueError,"CHECKPOINT_INCOMPLETE"):
                self.cache.restore("pictures","k",p/"bad",[name])
            self.assertFalse((p/"bad"/name).exists())

    def test_picture_replace(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp); a=p/"original"; a.mkdir()
            name="scene_01.jpg"; f=a/name
            f.write_bytes(b"\xff\xd8first\xff\xd9")
            self.cache.save("pictures","k",a,[name])
            f.write_bytes(b"\xff\xd8second\xff\xd9")
            self.cache.save("pictures","k",a,[name])
            self.assertTrue(self.cache.restore("pictures","k",p/"restored",[name]))
            self.assertEqual(f.read_bytes(),(p/"restored"/name).read_bytes())
            self.assertEqual(self.db.run("SELECT COUNT(*) n FROM morning_preview_chunks")[0][0]["n"],1)
if __name__=="__main__": unittest.main()
