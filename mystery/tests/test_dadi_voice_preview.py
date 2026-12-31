import base64
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from mystery.dadi_voice_preview import decode_reference, reference_bytes, ReferenceError, PROFILES, SECRET_LIMIT

class ReferenceTests(unittest.TestCase):
    def test_reject_missing_invalid_and_large_reference(self):
        with tempfile.TemporaryDirectory() as d:
            for value in ("","a!"*20,"a"*(SECRET_LIMIT+1),base64.b64encode(b"not ogg").decode()):
                with self.assertRaises(ValueError):
                    decode_reference(value,Path(d))

    def test_windows_wrapped_base64(self):
        raw=b"OggS"+b"fixture"
        encoded=base64.b64encode(raw).decode()
        certutil="-----BEGIN CERTIFICATE-----\r\n"+encoded[:8]+"\r\n"+encoded[8:]+"\r\n-----END CERTIFICATE-----"
        for value in (encoded,encoded+"\r\n","\ufeff"+encoded,certutil):
            self.assertEqual(reference_bytes(value),raw)

    def test_fixed_failure_codes(self):
        cases=[("", "REFERENCE_MISSING"),("x"*(SECRET_LIMIT+1),"REFERENCE_OVERSIZE"),
               ("!","REFERENCE_INVALID_BASE64"),(base64.b64encode(b"bad").decode(),"REFERENCE_NOT_OGG")]
        for value,code in cases:
            with self.assertRaisesRegex(ReferenceError,"^"+code+"$"):
                reference_bytes(value)

    @unittest.skipUnless(shutil.which("ffmpeg"),"ffmpeg needed")
    def test_decode_bounded_audio(self):
        # Synthetic non-speech fixture: tests codec and size, never treats it as a voice.
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"fixture.ogg"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","sine=frequency=500:duration=10",
                "-c:a","libopus","-b:a","24k","-vbr","off",str(source)],check=True)
            encoded=base64.b64encode(source.read_bytes()).decode()
            self.assertLess(len(encoded),SECRET_LIMIT)
            out=decode_reference(encoded,root)
            self.assertTrue(out.is_file())
            self.assertFalse((root/"reference.ogg").exists())

    def test_profiles_stay_bounded(self):
        self.assertEqual(set(PROFILES),set("BCD"))
        for p in PROFILES.values():
            self.assertTrue(.80<=p["tempo"]<=.90)
            self.assertTrue(.5<=p["exaggeration"]<=.8)
            self.assertTrue(.25<=p["cfg"]<=.5)

if __name__=="__main__":
    unittest.main()
