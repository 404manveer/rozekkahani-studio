"""The SEO pack made together with the reel (out/seo.json, out/cover.jpg), for the posting scripts. No pack, a broken pack or SEO_ENGINE=off -> None, and everything works as before."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load(platform):
    if os.environ.get("SEO_ENGINE", "").strip().lower() == "off" or not os.path.exists("out/seo.json"): return None
    try:
        from seo import words
        p = json.load(open("out/seo.json", encoding="utf-8")); bad = words.check(p)
        if bad: print("SEO pack not used:", ", ".join(bad)); return None
        return p[platform]
    except Exception as e: print("SEO pack not used:", type(e).__name__); return None


def cover():
    "the cover file, only if it is a real JPEG of a sensible size"
    p = "out/cover.jpg"
    if os.environ.get("SEO_ENGINE", "").strip().lower() == "off" or not os.path.exists(p): return None
    with open(p, "rb") as f: d = f.read()
    return d if d[:3] == b"\xff\xd8\xff" and d[-2:] == b"\xff\xd9" and 5000 < len(d) < 7_000_000 else None
