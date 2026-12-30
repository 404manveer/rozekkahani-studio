"""What is written -> what the free Hindi voice should really say. Only the sound changes, never the story file.

Two steps, both without any AI: spoken() writes numbers, times, money and abbreviations as words; sounds() corrects the
phonetic text of espeak-ng, where it differs from spoken Hindi. The word list is mystery/pronounce.json: add a line there
when a word sounds wrong. usage: python3 mystery/pronounce.py "शब्द"   shows both steps"""
import json
from pathlib import Path
import re
import sys

LIST = json.loads(Path(__file__).with_name("pronounce.json").read_text(encoding="utf-8"))
ONES = ("शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस "
        "तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास "
        "इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर "
        "छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे").split()


def number(n):
    "0 to 99,99,999 as people say it"
    if n < 100:
        return ONES[n]
    if n == 100:
        return "सौ"
    for size, name in ((100000, "लाख"), (1000, "हज़ार"), (100, "सौ")):
        if n >= size:
            return f"{number(n // size)} {name}" + (" " + number(n % size) if n % size else "")


def year(n):
    return f"{ONES[n // 100]} सौ" + (" " + ONES[n % 100] if n % 100 else "") if 1100 <= n < 2000 else number(n)


def clock(h, m):
    if m == 30:
        return {1: "डेढ़", 2: "ढाई"}.get(h, "साढ़े " + ONES[h])
    if m == 15:
        return "सवा " + ONES[h] if h != 1 else "सवा"
    if m == 45:
        return "पौने " + ONES[h % 12 + 1] if h % 12 else "पौने एक"
    return ONES[h] if not m else f"{ONES[h]} बजकर {ONES[m]} मिनट"


def spoken(text):
    "the same sentence, written the way it is said"
    text = text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    text = re.sub(r"(\d),(?=\d{2,3}\b)", r"\1", text)
    text = re.sub(r"\b(1[0-2]|0?[1-9])[:.]([0-5]\d)(?= ?(बजे|पर|को|तक|से|\W|$))(?: ?बजे)?", lambda m: clock(int(m[1]), int(m[2])) + ("" if int(m[2]) not in (0, 15, 30, 45) else " बजे"), text)
    text = re.sub(r"(?:₹|रु\.?|Rs\.?) ?(\d{1,7})", lambda m: number(int(m[1])) + " रुपये", text)
    text = re.sub(r"(?:सन|साल|वर्ष) (1[1-9]\d\d)\b|\b(1[1-9]\d\d)(?= (?:में|की|का|के|से)(?![\u0900-\u097F]))", lambda m: m[0].replace(m[1] or m[2], year(int(m[1] or m[2]))), text)
    text = re.sub(r"(\d{1,7}) ?%", lambda m: number(int(m[1])) + " प्रतिशत", text)
    text = re.sub(r"\d{1,7}", lambda m: number(int(m[0])), text)
    for wrong, right in LIST["words"].items():             # whole words only
        text = re.sub(rf"(?<![\w\u0900-\u097F]){re.escape(wrong)}(?![\w\u0900-\u097F])", right, text)
    text = text.replace("॥", "।").replace("—", ",").replace("–", ",").replace("…", ",")
    text = re.sub(r"[\"“”*_()\[\]]", "", text)             # quotation marks have no sound, but they change the rhythm of the voice
    return re.sub(r"\s*,[\s,]*", ", ", re.sub(r"\s+", " ", text)).strip(" ,")


def sounds(phonemes):
    "corrections of the phonetic text: spoken Hindi says pehle, shehar, behan, not pahale, shahar, bahan"
    for wrong, right in LIST["sounds"]:
        phonemes = re.sub(wrong, right, phonemes)
    return phonemes


def say(text, out, voice, speed, *, strict=False):
    "one line -> a sound file. -> seconds. If the phonetic way ever fails, the old way still speaks: a reel never dies because of an accent"
    import soundfile as sf
    from pipeline import models, tts
    if tts._K is None:
        from kokoro_onnx import Kokoro
        tts._K = Kokoro(models.get("kokoro-v1.0.onnx"), models.get("voices-v1.0.bin"))
    try:
        heard = sounds(tts._K.tokenizer.phonemize(spoken(text).replace("।", "."), "hi"))
        clip, rate = tts._K.create(heard, voice=voice, speed=speed, is_phonemes=True)
    except Exception as exc:
        if strict:
            raise RuntimeError("pronunciation correction failed") from None
        print("Pronunciation step skipped:", type(exc).__name__)
        return tts.kokoro(text, out, voice=voice, speed=speed, lang="hi")
    sf.write(out, clip, rate)
    return len(clip) / rate


if __name__ == "__main__":
    from kokoro_onnx.tokenizer import Tokenizer
    for line in sys.argv[1:]:
        plain = Tokenizer().phonemize(spoken(line).replace("।", "."), "hi")
        print(line, "|", spoken(line), "|", plain, "|", sounds(plain))

