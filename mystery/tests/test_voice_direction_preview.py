import base64
import io
import unittest
import wave

from mystery.voice_direction_preview import (TEXT, LINES, STYLES, MODEL, audio_from_response,
                                              direction_payload, request_body)


class VoiceDirectionTests(unittest.TestCase):
    def test_same_words_and_bounded_directions(self):
        self.assertEqual(" ".join(line for line, _ in direction_payload()), TEXT)
        for _, (rate, pause) in direction_payload():
            self.assertTrue(.85 <= rate <= 1.15 and 0 <= pause <= .5)
        for voice, style in STYLES.values():
            body = request_body(voice, style)
            self.assertEqual(body["model"], MODEL)
            self.assertEqual(body["input"][0]["content"][0]["text"], " ".join(LINES))
            self.assertEqual(body["response_format"], {"type": "audio"})

    def test_audio_response_rejects_missing_wrong_and_long_content(self):
        for blob in (b"text", b"RIFF0000WAVE"):
            with self.assertRaises((ValueError, EOFError, wave.Error)):
                audio_from_response({"steps": [{"type": "model_output", "content": [
                    {"type": "audio", "data": base64.b64encode(blob).decode()}]}]})
        with self.assertRaises(ValueError):
            audio_from_response({})
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as w:
            w.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            w.writeframes(b"\x00\x00" * 24000)
        blob = buffer.getvalue()
        self.assertEqual(audio_from_response({"steps": [{"type": "model_output", "content": [
            {"type": "audio", "data": base64.b64encode(blob).decode()}]}]}), blob)
