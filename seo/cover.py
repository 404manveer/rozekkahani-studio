"""The cover (thumbnail) of one reel: the best clear moment of the film, brighter and closer, with 2-4 big Hindi words. 1080 x 1920 JPEG.
Never a jump scare, never the end (no spoiler). If Hindi letters cannot be joined correctly here, the cover stays without words: better none than broken Hindi."""
import io, os, subprocess
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat, features

HERE = os.path.dirname(os.path.abspath(__file__)); FONT = os.path.join(HERE, "fonts", "Baloo2.ttf")
W, H = 1080, 1920
SAFE = (90, 290, 990, 1600)          # Instagram's profile shows only the middle (about y 240-1680), the apps lay their own words over the bottom
GHOSTS = {"white_lady", "ghost_child"}
LOOK = {"evening": dict(main=(255, 214, 64), second=(255, 255, 255), edge=(12, 6, 24), shade=(8, 4, 22), badge=(196, 24, 38)),
        "morning": dict(main=(255, 226, 60), second=(255, 255, 255), edge=(74, 22, 6), shade=(60, 20, 4), badge=(224, 84, 20))}


def frame(video, t):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"], check=True, capture_output=True, timeout=60).stdout
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    return im if im.size == (W, H) else im.resize((W, H), Image.LANCZOS)


def length(video):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video], text=True).strip())


def restless(video, fps=5):
    "how much the whole picture changes around each moment (a fade between two scenes shows both at once and must not become the cover)"
    w, h = 27, 48; raw = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-an", "-vf", f"fps={fps},scale={w}:{h}", "-pix_fmt", "gray", "-f", "rawvideo", "-"], check=True, capture_output=True, timeout=300).stdout
    f = [raw[i:i + w * h] for i in range(0, len(raw) - w * h + 1, w * h)]; d = [sum(abs(a - b) for a, b in zip(x, y)) / (w * h) for x, y in zip(f, f[1:])] or [0]
    def at(t):                                            # compared with the seconds around it: steady rain is no fade
        i = int(t * fps); near = sorted(d[max(0, i - 8):i + 8]) or [0]; return max(d[max(0, i - 2):i + 2] or [0]) - near[len(near) // 2]
    return at


def moments(story, timeline, seconds):
    "[(time, wish, faces that should be there)]: wish = how much the story wants this moment on the cover"
    if not story or not timeline: return [(seconds * k / 24, 0, 0) for k in range(1, 17)]                  # morning: the first two thirds, evenly
    kind = {n: (c or {}).get("type") for n, c in (story.get("cast") or {}).items()}; out = []; shots = story["shots"]; of = (story.get("series") or {}).get("of", 1)
    end = int(len(shots) * .6)
    try: end = min(end, int(story["beats"]["final_reveal"]["shot"]) - 1)
    except (KeyError, TypeError, ValueError): pass
    for q in timeline:
        n = q["n"]; sc = shots[n - 1].get("scene") or {}; who = sc.get("actors") or []
        if n > max(end, 2) or "scare" in q or sc.get("scare") or sc.get("insert") or sc.get("thought"): continue
        wish = 1.5 if n == 1 else 0
        wish += 2 if any((kind.get(a.get("name")) or a.get("name")) in GHOSTS for a in who) else 0
        wish += 1 if any(a.get("mood") in ("scared", "shocked", "cry", "crying", "angry") for a in who) else 0
        wish += .5 * min(len(who), 2) - (1 if not who else 0)
        d = q["t1"] - q["t0"]; faces_due = sum((kind.get(a.get("name")) or a.get("name")) != "white_lady" for a in who); out += [(q["t0"] + d * k, wish, faces_due) for k in (.3, .44, .58, .72, .86)]
    return out


def quality(im):
    "0-10: can one see something at the size of a thumbnail?"
    s = im.resize((108, 192), Image.BILINEAR); g = s.convert("L"); mid = g.crop((8, 30, 100, 160)); st = ImageStat.Stat(mid)
    light = min(st.mean[0], 110) / 110 * 3; contrast = min(st.stddev[0], 55) / 55 * 3
    sharp = min(ImageStat.Stat(im.convert("L").resize((360, 640)).filter(ImageFilter.FIND_EDGES)).mean[0], 14) / 14 * 2     # a cross-fade between two pictures is soft
    colour = min(ImageStat.Stat(s.convert("HSV")).mean[1], 130) / 130 * 2
    return light + contrast + sharp + colour


def interest(im):
    "small map of where the eye goes: strong light, strong colour, strong edges"
    s = im.resize((54, 96), Image.BILINEAR); g = s.convert("L"); back = g.filter(ImageFilter.GaussianBlur(14))
    a = ImageChops.difference(g, back); sat = s.convert("HSV").split()[1]; b = ImageChops.difference(sat, sat.filter(ImageFilter.GaussianBlur(14))); e = g.filter(ImageFilter.FIND_EDGES)
    m = ImageChops.add(ImageChops.add(a, b, 1.6), e, 1.4); ImageDraw.Draw(m).rectangle((0, 0, 53, 95), outline=0, width=2)
    return m.filter(ImageFilter.GaussianBlur(3))


def faces(im):
    "[(x, y, half size)] of cartoon faces: two white eyes with dark pupils side by side. [] = none found or OpenCV is missing"
    try: import cv2, numpy as np
    except ImportError: return []
    hsv = cv2.cvtColor(np.array(im.resize((540, 960))), cv2.COLOR_RGB2HSV); v = hsv[..., 2]; eyes = []
    for lv in (110, 140, 170, 200):
        m = ((v > lv) & (hsv[..., 1] < 120)).astype(np.uint8) * 255; cs, tree = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        for i, c in enumerate(cs):
            hull = cv2.convexHull(c); area = cv2.contourArea(hull); x, y, w, h = cv2.boundingRect(c)
            if tree[0][i][3] != -1 or not 40 < area < 4000 or not .55 < w / max(1, h) < 1.6 or area / (w * h) < .62: continue
            mk = np.zeros(m.shape, np.uint8); cv2.fillConvexPoly(mk, hull, 255); inside = v[mk > 0]
            if .04 < (inside < lv * .45).mean() < .5 and (m[mk > 0] > 0).mean() > .4: eyes.append((x + w / 2, y + h / 2, w))
    pairs = []
    for i, p in enumerate(eyes):
        for q in eyes[i + 1:]:
            d, s = abs(p[0] - q[0]), max(p[2], q[2])
            if .6 * s < d < 2.4 * s and abs(p[1] - q[1]) < .7 * s and min(p[2], q[2]) > .5 * s: pairs.append((p[0] + q[0], p[1] + q[1], s * 2 * 2.5))
    out = []
    for p in sorted(pairs, key=lambda p: -p[2]):
        if all(abs(p[0] - f[0]) + abs(p[1] - f[1]) > f[2] * 1.2 for f in out): out.append(p)
    return out


def label_there(fs):
    "the film's own PART label looks like two pairs of eyes at the top middle: such a frame would show the part number twice"
    return any(110 < y < 280 and 330 < x < 750 and r < 130 for x, y, r in fs)


def layout(im, fs, talls, evening, ghost):
    "talls = height of the words, big first. -> (points, crop box, y of the words, which size). Tries closer views and both places for the words: every face stays free and as big as possible"
    m = interest(im); best = None
    for zoom in ((1, 1.1) if ghost else (1, 1.12, 1.25, 1.4, 1.55) if fs else (1,)):
        w, h = W / zoom, H / zoom; xs = sorted({0, (W - w) / 2, W - w} | {min(max(f[0] - w / 2, 0), W - w) for f in fs}); ys = sorted({0, (H - h) / 2, H - h} | {min(max(f[1] - h * k, 0), H - h) for f in fs for k in (.3, .62)})
        for x0 in xs:
            for y0 in ys:
                view = [((x - x0) * zoom, (y - y0) * zoom, r * zoom) for x, y, r in fs]
                for k, tall, y in ((k, t, y) for k, t in enumerate(talls) for y in (SAFE[1] + 20, SAFE[3] - t)):
                    p = -.6 * k
                    for fx, fy, r in view:
                        hidden = max(0, min(fy + r, y + tall) - max(fy - r, y)) / (2 * r); cut = max(0, r - fx, fx + r - W, r - fy, fy + r - H) / r
                        p += min(r, 230) / 100 - 9 * hidden - 5 * cut - (2 if not SAFE[1] - 60 < fy < SAFE[3] + 120 else 0)
                    under = m.crop((int((x0 + 60) / 20), int((y0 + y / zoom) / 20), int((x0 + w - 60) / 20), max(int((y0 + y / zoom) / 20) + 1, int((y0 + (y + tall) / zoom) / 20))))
                    p -= ImageStat.Stat(under).mean[0] / 40 + (.35 if y < H / 2 and not evening else 0)     # morning pictures: faces are mostly in the upper half
                    if best is None or p > best[0] + 1e-6: best = (p, (int(x0), int(y0), int(x0 + w), int(y0 + h)), int(y), k)
    return best


def grade(im, evening):
    "night pictures are too dark for a small thumbnail: lift the middle tones, keep black black"
    mean = ImageStat.Stat(im.convert("L")).mean[0]; want = 104 if evening else 125
    gamma = max(.55, min(1.0, 1 - (want - mean) / 150)) if mean < want else 1.0
    im = im.point([int(255 * (i / 255) ** gamma + .5) for i in range(256)] * 3); im = ImageEnhance.Contrast(im).enhance(1.12); im = ImageEnhance.Color(im).enhance(1.25)
    v = Image.new("L", (54, 96), 0); ImageDraw.Draw(v).ellipse((-14, -10, 68, 106), fill=255); v = v.filter(ImageFilter.GaussianBlur(12)).resize((W, H), Image.BICUBIC)
    return Image.composite(im, ImageEnhance.Brightness(im).enhance(.45), v)


def font(size, weight=800):
    f = ImageFont.truetype(FONT, size, layout_engine=ImageFont.Layout.RAQM); f.set_variation_by_axes([weight]); return f


def can_write():
    try: return features.check("raqm") and features.check("fribidi") is not False and os.path.exists(FONT)
    except ValueError: return features.check("raqm") and os.path.exists(FONT)


def lines_of(text):
    "one or two lines, as even as possible"
    w = text.split()
    if len(w) < 2: return [text]
    f = font(100); cut = min(range(1, len(w)), key=lambda i: max(f.getlength(" ".join(w[:i])), f.getlength(" ".join(w[i:]))))
    return [" ".join(w[:cut]), " ".join(w[cut:])]


def measure(text, badge, big=270):
    "-> (lines, sizes, whole height)"
    rows = lines_of(text); room = SAFE[2] - SAFE[0]; sizes = []
    for r in rows:
        s = big
        while s > 90 and font(s).getlength(r, language="hi") + s * .2 > room: s -= 6
        sizes.append(s)
    small = min(sizes); sizes = [min(s, int(small * 1.35)) for s in sizes]                             # one long line must not look like a footnote
    return rows, sizes, sum(int(s * 1.02) for s in sizes) + (158 if badge else 0)


def write(im, rows, sizes, tall, y, look, badge=""):
    hs = [int(s * 1.02) for s in sizes]
    # soft dark band behind the words, so they can be read on every picture
    band = Image.new("L", (54, 96), 0); ImageDraw.Draw(band).rectangle((0, max(0, y / 20 - 3), 54, (y + tall) / 20 + 2), fill=175); band = band.filter(ImageFilter.GaussianBlur(5)).resize((W, H), Image.BICUBIC)
    im = Image.composite(Image.new("RGB", (W, H), look["shade"]), im, band); d = ImageDraw.Draw(im); boxes = []
    if badge:
        f = font(66); w = f.getlength(badge) + 56; x = (W - w) / 2
        d.rounded_rectangle((x, y, x + w, y + 92), 24, fill=look["badge"], outline=(255, 255, 255), width=5); d.text((W / 2, y + 50), badge, font=f, fill=(255, 255, 255), anchor="mm"); y += 158
    for i, (r, s, h) in enumerate(zip(rows, sizes, hs)):
        f = font(s); at = (W / 2, y + h * .5); edge = max(9, s // 13)
        glow = Image.new("L", (W, H), 0); ImageDraw.Draw(glow).text((at[0], at[1] + s // 16), r, font=f, fill=255, anchor="mm", stroke_width=edge + 4, stroke_fill=255, language="hi")
        im.paste(look["edge"], (0, 0), glow.filter(ImageFilter.GaussianBlur(10))); d = ImageDraw.Draw(im)
        d.text(at, r, font=f, fill=look["main"] if i == len(rows) - 1 else look["second"], anchor="mm", stroke_width=edge, stroke_fill=look["edge"], language="hi")
        boxes.append(d.textbbox(at, r, font=f, anchor="mm", stroke_width=edge, language="hi")); y += h
    return im, boxes


def make(video, out, text="", kind="evening", story=None, timeline=None, part=1, of=1, keep=0):
    "-> dict(time, quality, text, boxes). Writes the cover; keep = also write that many other pictures (out_2.jpg ...)"
    end = length(video) - 6                                                                              # the closing card is never a cover
    writes = bool(text) and can_write(); badge = f"भाग {part}" if of > 1 and writes else ""; sets = [measure(text, badge, b) for b in (270, 200)] if writes else [([], [], 0)]
    ranked = []; evening = kind == "evening"; moving = restless(video)
    for t, wish, due in moments(story, timeline, end):
        if not 0 <= t < end: continue
        im = frame(video, t); fs = faces(im)
        if evening and label_there(fs): continue
        ghost = wish >= 2; wish -= 3 * max(0, due - len(fs)) + min(4, max(0, moving(t) - 1.2))          # somebody blinks, or two pictures overlap
        p, box, y, k = layout(im, fs, [m[2] for m in sets], evening, ghost); ranked.append((quality(im) + wish + max(-6, min(p, 5)), t, im, box, y, k, len(fs)))
    ranked.sort(key=lambda r: -r[0]); picks = []
    for r in ranked:                                                                                     # the others must be other moments
        if all(abs(r[1] - p[1]) > 3 for p in picks): picks.append(r)
        if len(picks) > keep: break
    info = None
    for i, (q, t, im, box, y, k, n) in enumerate(picks):
        im = im if box == (0, 0, W, H) else im.crop(box).resize((W, H), Image.LANCZOS); im = grade(im, evening); boxes = []
        if writes: im, boxes = write(im, *sets[k], y, LOOK[kind], badge)
        name = out if i == 0 else out.replace(".jpg", f"_{i + 1}.jpg"); im.save(name, "JPEG", quality=90, optimize=True)
        info = info or dict(time=round(t, 2), quality=round(q, 1), faces=n, text=text if writes else "", boxes=[[int(v) for v in b] for b in boxes], bytes=os.path.getsize(out))
    return info
