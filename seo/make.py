"""One SEO pack for one finished reel:  python3 -m seo.make evening|morning STORY VIDEO OUTDIR [TIMELINE]
Writes OUTDIR/seo.json (title, description, tags, captions), OUTDIR/cover.jpg and OUTDIR/seo_preview.txt (for the owner's Telegram).
Never stops a reel: every problem ends with a missing file, and then the posting scripts do exactly what they did before this engine.
The log is public, so it never shows a title or a line of the story."""
import json, os, sys
from . import words


def preview(p):
    y = p["youtube"]; other = "\n".join("• " + x for x in p["others"][:3])
    return f"🔎 Title: {y['title']}\n\n🏷️ {' '.join(x for x in p['instagram']['caption'].split() if x.startswith('#'))}" + (f"\n\nOther title ideas:\n{other}" if other else "")


def run(kind, story_path, video, out, timeline_path="", ask=words.ask):
    raw = open(story_path, encoding="utf-8").read(); data = json.loads(raw) if kind == "evening" else None
    st = words.from_evening(data) if kind == "evening" else words.from_morning(raw)
    if not st["title"]: raise ValueError("the story has no title")
    ai = None
    try: ai = ask(words.prompt(st))
    except Exception as e: print("[seo] no AI ideas:", type(e).__name__)
    pack = words.build(st, ai); bad = words.check(pack)
    if bad and ai: print("[seo] pack with AI ideas refused:", ", ".join(bad)); pack = words.build(st); bad = words.check(pack)
    if bad: raise ValueError("pack refused: " + ", ".join(bad))
    try:
        from . import cover
        tl = json.load(open(timeline_path, encoding="utf-8")) if timeline_path and os.path.exists(timeline_path) else None
        c = cover.make(video, os.path.join(out, "cover.jpg"), pack["cover_text"], kind, data, tl, st["part"], st["of"]); pack["cover"] = {k: c[k] for k in ("time", "quality", "faces")}
        print(f"[seo] cover at {c['time']} s, quality {c['quality']}, {c['faces']} face(s), {'with' if c['text'] else 'WITHOUT'} words, {c['bytes'] // 1000} KB")
    except Exception as e: print("[seo] no cover:", type(e).__name__, str(e)[:120])
    with open(os.path.join(out, "seo.json"), "w", encoding="utf-8") as f: json.dump(pack, f, ensure_ascii=False, indent=1)
    with open(os.path.join(out, "seo_preview.txt"), "w", encoding="utf-8") as f: f.write(preview(pack)[:1000])
    print(f"[seo] ready: {pack['by']}, points {pack['score']}, group {pack['group']}, title {words.units(pack['youtube']['title'])} signs, {len(pack['youtube']['tags'])} tags"); return pack


if __name__ == "__main__":
    try: run(*sys.argv[1:6])
    except Exception as e: print("[seo] no pack, the reel is posted the old way:", type(e).__name__, str(e)[:120])
