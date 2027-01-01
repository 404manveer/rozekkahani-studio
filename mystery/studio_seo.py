"""Zero-model SEO for a private, already approved and rendered studio episode.
Reuse the existing SEO policy and cover renderer. No publishing or raw logs.
"""
import argparse
import json
from pathlib import Path

GROUPS = {"lesson": "moral", "motivation": "inspiring", "suspense": "mystery"}


def context(script, slot):
    from seo import words
    # Both Studio formats include explicit series/part metadata and ordered shots.
    # Avoid the legacy morning weekday guess and doubled hook.
    st = words.from_evening(script)
    genre = script["genre"]
    st.update(kind=slot, group=GROUPS.get(genre, genre))
    if st["group"] not in words.G:
        raise ValueError("unknown SEO genre")
    return st


def run(slot, source, video, out, timeline=None):
    from seo import words
    from seo.make import preview
    script = json.loads(Path(source).read_text(encoding="utf-8"))
    out = Path(out)
    st = context(script, slot)
    pack = words.build(st)                 # no AI; source-derived, platform-specific
    if words.check(pack):
        raise ValueError("SEO validation failed")
    try:
        from seo import cover
        tl = json.loads(Path(timeline).read_text()) if timeline and Path(timeline).exists() else None
        c = cover.make(str(video), str(out/"cover.jpg"), pack["cover_text"], slot,
                       script if slot == "evening" else None, tl, st["part"], st["of"])
        pack["cover"] = {k: c[k] for k in ("time", "quality", "faces")}
    except Exception:
        (out/"cover.jpg").unlink(missing_ok=True)
        print("Private SEO cover unavailable; metadata only")
    (out/"seo.json").write_text(json.dumps(pack, ensure_ascii=False, indent=1), encoding="utf-8")
    (out/"seo_preview.txt").write_text(preview(pack), encoding="utf-8")
    print("Private SEO pack ready (zero model calls)")
    return pack


def main():
    p = argparse.ArgumentParser()
    p.add_argument("slot", choices=["morning", "evening"])
    p.add_argument("source")
    p.add_argument("video")
    p.add_argument("out")
    p.add_argument("timeline", nargs="?")
    a = p.parse_args()
    try:
        run(a.slot, a.source, a.video, a.out, a.timeline)
    except Exception as exc:
        # Only class, never exception message (could contain unpublished text).
        print("Private SEO unavailable:", type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
