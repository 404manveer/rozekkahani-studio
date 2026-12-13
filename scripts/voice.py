"""
Turns an approved story's narration into a voiceover (out/voice.wav)
using Gemini text-to-speech. Uses only Python's standard library.
"""
import base64, json, os, re, sys, urllib.request, urllib.error

payload = json.loads(os.environ.get("PAYLOAD") or "{}")
script = payload.get("script", "")
lang = payload.get("lang", "hi")

def field(name):
    m = re.search(rf"^{name}:\s*(.+)$", script, re.M)
    return m.group(1).strip() if m else ""

# What gets spoken: HOOK + every scene's Narration + ENDING
parts = [field("HOOK")]
parts += [n.strip() for n in re.findall(r"^Narration:\s*(.+)$", script, re.M)]
parts.append(field("ENDING"))
text = "\n".join(p for p in parts if p)
if not text:
    sys.exit("No narration found in the script")

style = (
    "warm, emotional Indian storyteller speaking natural Hindi, calm and clear, short pauses between sentences"
    if lang == "hi" else
    "warm, emotional storyteller, calm and clear, short pauses between sentences"
)

body = {
    "model": os.environ.get("TTS_MODEL", "gemini-3.8-flash-tts"),
    "input": [{
        "type": "user_input",
        "content": [{
            "type": "text",
            "text": text,
            "annotations": [{"type": "speech_metadata", "style": style}],
        }],
    }],
    "response_format": {"type": "audio"},
    "generation_config": {"speech_config": [{"voice": os.environ.get("TTS_VOICE", "Charon")}]},
}

req = urllib.request.Request(
    "https://generativelanguage.googleapis.com/v1beta/interactions",
    data=json.dumps(body).encode("utf-8"),
    headers={"content-type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]},
    method="POST",
)
try:
    with urllib.request.urlopen(req, timeout=300) as r:
        data = json.load(r)
except urllib.error.HTTPError as e:
    sys.exit(f"TTS error {e.code}: {e.read().decode()[:500]}")

audio = [
    c for s in data.get("steps", []) if s.get("type") == "model_output"
    for c in s.get("content", []) if c.get("type") == "audio"
]
if not audio:
    sys.exit("No audio in TTS response: " + json.dumps(data)[:500])

os.makedirs("out", exist_ok=True)
with open("out/voice.wav", "wb") as f:
    f.write(base64.b64decode(audio[-1]["data"]))
with open("out/narration.txt", "w", encoding="utf-8") as f:
    f.write(text)
print("Saved out/voice.wav")
