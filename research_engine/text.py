"""Hindi and English text comparison without any AI. It compares words and letters, not meaning:
it can find repeats, it cannot prove that two ideas are different or that something is copied."""
import re
import unicodedata

STOP = set("""the a an of and or to in on is are was were his her him he she it that this who with for by from at as be has have not no
एक का की के को है हैं था थी थे से में पर और ने तो भी ही कि जो वह वे यह ये उस उसका उसकी उसके इस अब फिर कर रहा रही रहे गया गई गए हो होता लिए अपने अपनी अपना""".split())
SAME = {"horror": "डर भूत डरावनी डरावना भूतिया haunted scary ghost", "mystery": "रहस्य राज़ पहेली puzzle detective जासूस", "suspense": "सस्पेंस तनाव tension",
        "psychological": "मन याद भ्रम memory perception", "emotional": "भावुक रिश्ता relationship family परिवार", "interactive": "सवाल पहेली challenge question",
        "evidence": "सबूत सुराग clue proof निशान trace physical", "opening": "शुरुआत hook hooks", "ending": "अंत finale payoff", "first": "मैं i"}


def normal(text):
    "one spelling for the many ways the same Hindi word is typed"
    text = unicodedata.normalize("NFD", str(text or "")).replace("\u093c", "").replace("\u0901", "\u0902")       # nukta, chandrabindu
    text = re.sub("[\u200b-\u200d\ufeff\u0300-\u036f]", "", unicodedata.normalize("NFC", text)).lower()
    return "".join(str(ord(c) - 0x966) if "\u0966" <= c <= "\u096f" else c for c in text)


STOP = {normal(w) for w in STOP}
SAME = {normal(k): {normal(w) for w in v.split()} for k, v in SAME.items()}


def words(text):
    return [w for w in re.findall(r"[\u0900-\u0963a-z0-9]+(?:-[a-z0-9]+)*", re.sub(r"\b(small|few people|two people)( cast)?\b", lambda m: "small-cast" if m[2] or " " in m[1] else m[0], normal(text))) if w not in STOP]


def widen(tokens):
    "a Hindi question also finds English labels, and the other way round"
    out = set(tokens)
    for key, others in SAME.items():
        if key in out or out & others:
            out = out - others | {key}
    return out


def grams(text, n=3):
    text = " ".join(words(text))
    return {text[i:i + n] for i in range(len(text) - n + 1)}


def overlap(a, b):
    "share of the smaller set, 0 to 1"
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


def dice(a, b):
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def similar(a, b):
    "0 to 1. Words count more than letters"
    x, y = set(words(a)), set(words(b))
    if min(len(x), len(y)) < 3:
        return 1.0 if x and x == y else 0.0
    return round(.7 * overlap(x, y) + .3 * dice(grams(a), grams(b)), 3)


def long_copy(text, source, most=12):
    "do more than `most` words in a row come from the source?"
    a, b = (re.findall(r"[\u0900-\u0963a-z0-9]+", normal(t)) for t in (text, source))
    runs = {tuple(b[i:i + most + 1]) for i in range(len(b) - most)}
    return any(tuple(a[i:i + most + 1]) in runs for i in range(len(a) - most))
