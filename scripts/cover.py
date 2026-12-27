"""
Chooses the cover (profile picture of the Reel) of an evening part and prints its time in milliseconds.
Why: every evening part fades in from black, and Instagram uses the very first frame, so the cover was a black square.
Order: a clear frame of a ghost shot, else of a shot with people, else the clearest frame. Never the jump scare and never the last quarter (no spoiler).
usage: cover.py final.mp4 [story.json] [timeline.json]      prints nothing if it cannot decide (then Instagram takes frame 0 as before)
"""
import json, os, statistics, subprocess, sys
W, H, STEP = 54, 96, 0.5
GHOSTS = {"white_lady", "ghost_child"}


def frames(video):
    "[(seconds, brightness, contrast)] of the middle square, the part that the profile shows"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-an", "-vf", f"fps={1 / STEP:g}:round=near:start_time=0,scale={W}:{H}", "-pix_fmt", "gray", "-f", "rawvideo", "-"], check=True, capture_output=True).stdout
    out = []
    for i in range(len(raw) // (W * H)):
        g = raw[i * W * H:(i + 1) * W * H][W * (H - W) // 2:W * (H + W) // 2]
        out.append((i * STEP, statistics.fmean(g), statistics.pstdev(g)))
    return out


def shot_times(story, timeline):
    "-> (ghost shots, shots with people). Only the middle of a shot: at its start and end somebody may still be walking in or out."
    kind = {n: c.get("type") for n, c in (story.get("cast") or {}).items()}; ghost, people = [], []
    for q in timeline:
        sc = story["shots"][q["n"] - 1].get("scene") or {}; who = [a.get("name") for a in sc.get("actors") or []]
        if "scare" in q or not who or sc.get("insert"):
            continue
        d = q["t1"] - q["t0"]; span = (q["t0"] + .3 * d, q["t0"] + .7 * d); people.append(span)
        if any((kind.get(n) or n) in GHOSTS for n in who):
            ghost.append(span)
    return ghost, people


def choose(fr, ghost, people, story_end):
    good = [f for f in fr if 2 <= f[0] <= story_end * .75]; inside = lambda spans, least: [f for f in good if f[1] >= least and any(a <= f[0] <= b for a, b in spans)]
    pick = max(inside(ghost, 38) or inside(people, 38) or good, key=lambda f: min(f[1], 90) + .8 * f[2], default=None)
    return pick if pick and pick[1] >= 25 else None


if __name__ == "__main__":
    try:
        story, tl = [json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None for p in (sys.argv[2:] + ["", ""])[:2]]
        fr = frames(sys.argv[1]); spans = [], []
        try: spans = shot_times(story, tl) if story and tl else spans
        except (KeyError, IndexError, TypeError, AttributeError) as e: print("no shot list:", e, file=sys.stderr)
        p = choose(fr, *spans, tl[-1]["t1"] if tl else fr[-1][0])
        if p: print(int(p[0] * 1000)); print(f"cover at {p[0]} s, brightness {p[1]:.0f}, {len(spans[0])} ghost shots, {len(spans[1])} with people", file=sys.stderr)
    except Exception as e:
        print("no cover chosen:", type(e).__name__, e, file=sys.stderr)
