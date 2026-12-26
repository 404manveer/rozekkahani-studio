#!/usr/bin/env python3
"""Static checks of the magical-night-outro component (run by tests/test_outro.py and by the workflow before rendering)."""
import json, os, sys
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
REQUIRED_LINE = "लाइक और फ़ॉलो कर लीजिए, कल मिलते हैं, दादी की कहानी में।"
FORBIDDEN_ON_SCREEN = ["like", "follow", "subscribe", "लाइक", "फॉलो", "फ़ॉलो", "सब्सक्राइब", "कल फिर मिलते हैं", "कल मिलते हैं"]
def check():
    errs = []; c = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
    for f in ("profile.png", "name.png", "narration.txt", "magical_night_outro.py", "render_preview.py", "append_outro.py", "BRANDING.md"):
        if not os.path.exists(os.path.join(HERE, f)): errs.append(f"missing file: {f}")
    im = Image.open(os.path.join(HERE, "profile.png")); 
    if im.size[0] != im.size[1]: errs.append(f"profile picture is not square: {im.size}")
    if c["text_on_screen"] != ["Dadi Ki Kahani"]: errs.append("the only text on the card must be the page name 'Dadi Ki Kahani'")
    for t in c["text_on_screen"]:
        if any(w.lower() in t.lower() for w in FORBIDDEN_ON_SCREEN): errs.append(f"forbidden words on the card: {t}")
    if open(os.path.join(HERE, "narration.txt"), encoding="utf-8").read().strip() != REQUIRED_LINE: errs.append("closing narration changed (spoken line must be the approved one)")
    a = c["audio"]
    if a.get("whoosh") or a.get("music"): errs.append("no whoosh and no music on the closing card")
    if c["page_name"]["file"] != "name.png" or c["profile"]["file"] != "profile.png": errs.append("the card must use the real profile picture and the page-name image")
    t = c["timing"]
    if t["tail"] < 1.0: errs.append("tail after the voice is too short (voice could be cut)")
    return errs
if __name__ == "__main__":
    e = check(); [print("FAIL", x) for x in e]; print("magical-night-outro:", "OK" if not e else f"{len(e)} problem(s)"); sys.exit(1 if e else 0)
