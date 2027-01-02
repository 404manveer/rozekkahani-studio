"""Shared, offline PCM and text helpers from the successful mixed-engine audition."""
import io
import struct
import unicodedata
import wave

GAP = .08
MAX_DURATION = 150
GENRES = ("motivation", "lesson", "emotional")
MAX_GROUPS = 16

def validate_wav(raw):
    if not raw.startswith(b"RIFF") or raw[8:12] != b"WAVE":
        raise ValueError("not wav")
    with wave.open(io.BytesIO(raw), "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2 or not 8000 <= w.getframerate() <= 48000:
            raise ValueError("unsupported PCM")
        seconds = w.getnframes() / w.getframerate()
        if not .15 <= seconds <= 45:
            raise ValueError("invalid length")
        frames = w.readframes(w.getnframes())
        if len(frames) != w.getnframes() * 2 or max(abs(x[0]) for x in struct.iter_unpack("<h", frames)) < 328:
            raise ValueError("silent or incomplete PCM")
        return seconds

def concatenate(paths, destination):
    spans = []
    frames = 0
    with wave.open(str(destination), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        for index, path in enumerate(paths):
            validate_wav(path.read_bytes())
            with wave.open(str(path), "rb") as w:
                rate = w.getframerate()
                if index == 0:
                    out.setframerate(rate)
                    expected_rate = rate
                elif rate != expected_rate:
                    raise ValueError("inconsistent sample rate")
                if index:
                    gap_frames = round(rate * GAP)
                    out.writeframes(b"\0" * (2 * gap_frames))
                    frames += gap_frames
                start = frames / rate
                frames += w.getnframes()
                if frames / rate > MAX_DURATION:
                    raise ValueError("audio duration exceeds pilot limit")
                out.writeframes(w.readframes(w.getnframes()))
                spans.append({"start": round(start, 3), "end": round(frames/rate, 3)})
    if not spans:
        raise ValueError("empty narration")
    return spans

def words(text):
    # Retain Hindi combining marks/matras; ignore punctuation and formatting.
    text = unicodedata.normalize("NFC", text).casefold()
    return "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in text).split()

def lines(shots):
    return [v for s in shots for v in s["voices"]]
