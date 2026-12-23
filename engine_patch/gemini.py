"""Gemini fallback for characters MediaPipe can't read (animals, or faces it misses).
Needs GEMINI_API_KEY in the environment (a GitHub Actions secret); the key is never written anywhere.
GEMINI_MODEL picks the model (default below, from Google's image-understanding docs example, Nov 2026).
Returns, per character: label, kind, box, polygon cut-out, eye points, head box, neck point, tail base/tip."""
import base64, json, os, re, urllib.request, urllib.error, cv2, numpy as np
API = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
PATIENCE = 4   # tries per model when it is only busy (503/500); the free Gemini is often busy for minutes
TOTAL_WAIT = 480   # seconds of Gemini waiting allowed in the WHOLE render (keeps a busy Gemini from making the video take 30+ minutes)
SPENT = [0.0]
DEAD = set()   # models whose free quota is used up in this run: not tried again
MODELS = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-3.8-flash", "gemini-3.5-flash", "gemini-2.5-flash", "gemini-flash-lite-latest"] if m]   # tried in order; busy/quota/unknown model -> next
PROMPT = """You are labelling a cartoon story illustration for a 2D puppet animator.
For EVERY character (person or animal) in the picture, return one JSON object. Return ONLY a JSON list.
Coordinates are integers normalised to 0-1000 over the WHOLE image. Points are [y, x]. Boxes are [ymin, xmin, ymax, xmax].
Keys:
 "label": short name, e.g. "girl", "puppy";
 "kind": "human" or "animal";
 "box_2d": box around the whole character;
 "mask": the character's outline as a polygon, a list of [x, y] points (at least 12 points, clockwise);
 "head_box": box around the head (include ears and hair);
 "eyes": list of the visible eye centres, each [y, x] (0, 1 or 2 items);
 "eye_size": the eye height, in the same 0-1000 units;
 "neck": [y, x] where the head joins the body;
 "tail_base": [y, x] or null;  "tail_tip": [y, x] or null;
 "facing": "left", "right" or "front".
Do not include background objects, furniture or ground."""
def available(): return bool(os.environ.get("GEMINI_API_KEY"))
def _call(img_bgr, prompt, timeout=90):
    import time
    if SPENT[0] > TOTAL_WAIT: raise RuntimeError('Gemini total waiting budget used up for this run; continuing without it')
    t0 = time.time()
    try: return _call_inner(img_bgr, prompt, timeout)
    finally: SPENT[0] += time.time() - t0
def _call_inner(img_bgr, prompt, timeout=90):
    import time
    ok, buf = cv2.imencode(".jpg", img_bgr, [cv2.IMWRITE_JPEG_QUALITY, 92])
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(buf.tobytes()).decode()}},
                                    {"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}
    last = None; t_start = time.time()
    for model in MODELS:
        if model in DEAD: continue
        if time.time() - t_start > 240: break      # one picture may wait at most ~4 minutes for Gemini
        for attempt in range(PATIENCE):
            req = urllib.request.Request(API.format(m=model), data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r: res = json.load(r)
                txt = "".join(p.get("text", "") for p in res["candidates"][0]["content"]["parts"])
                return parse(txt)
            except urllib.error.HTTPError as e:
                last = e; detail = e.read()[:120]
                print(f"[gemini] {model} attempt {attempt + 1}: HTTP {e.code} {detail!r}")
                if e.code == 429: DEAD.add(model); break                  # quota used up: skip this model for the rest of the run
                if time.time() - t_start > 240: break
                if e.code in (500, 503): time.sleep(min(60, 8 * (attempt + 1) ** 2)); continue   # busy: wait longer each time (8, 32, 60 s ...), then next model
                DEAD.add(model); break                                    # 400/404: will never work
            except Exception as e:                                         # timeout, bad JSON, empty answer
                last = e; print(f"[gemini] {model} attempt {attempt + 1}: {type(e).__name__} {str(e)[:100]}"); time.sleep(2)
    raise last if last else RuntimeError("no Gemini model answered")
def parse(txt):
    """Tolerant JSON parse: strips ``` fences, accepts a dict with a list inside."""
    txt = re.sub(r"^```(json)?|```$", "", txt.strip(), flags=re.M).strip()
    d = json.loads(txt)
    if isinstance(d, dict): d = next((v for v in d.values() if isinstance(v, list)), [d])
    return d
def to_pixels(item, W, H):
    """Convert one Gemini answer to image pixels. Returns None if a required field is missing or malformed."""
    try:
        Y = lambda v: float(v) / 1000 * H; X = lambda v: float(v) / 1000 * W
        pt = lambda p: None if p is None else (X(p[1]), Y(p[0]))
        bx = lambda b: (X(b[1]), Y(b[0]), X(b[3]), Y(b[2]))
        poly = np.array([(X(p[0]), Y(p[1])) for p in item["mask"]], np.float32) if isinstance(item.get("mask"), list) else None
        mask = None
        if poly is not None and len(poly) >= 6:
            mask = np.zeros((H, W), np.uint8); cv2.fillPoly(mask, [poly.astype(np.int32)], 255)
        elif isinstance(item.get("mask"), str) and "base64," in item["mask"]:          # older Gemini: PNG mask inside box_2d
            x1, y1, x2, y2 = [int(round(v)) for v in bx(item["box_2d"])]
            png = cv2.imdecode(np.frombuffer(base64.b64decode(item["mask"].split("base64,")[1]), np.uint8), cv2.IMREAD_GRAYSCALE)
            mask = np.zeros((H, W), np.uint8)
            if x2 > x1 and y2 > y1: mask[y1:y2, x1:x2] = (cv2.resize(png, (x2 - x1, y2 - y1)) > 127) * 255
        return dict(label=str(item.get("label", "?")), kind=item.get("kind", "animal"), box=bx(item["box_2d"]), mask=mask,
                    head_box=bx(item["head_box"]), eyes=[pt(e) for e in item.get("eyes", []) if e],
                    eye_size=Y(item.get("eye_size", 20)), neck=pt(item.get("neck")),
                    tail_base=pt(item.get("tail_base")), tail_tip=pt(item.get("tail_tip")), facing=item.get("facing", "front"))
    except (KeyError, TypeError, ValueError, IndexError):
        return None
def characters(img_bgr):
    if not available(): return None
    H, W = img_bgr.shape[:2]
    try:
        raw = _call(img_bgr, PROMPT)
    except Exception as e:                      # network, quota, bad JSON: the caller falls back
        print("[gemini] failed:", type(e).__name__, str(e)[:200]); return None
    return [c for c in (to_pixels(i, W, H) for i in raw if isinstance(i, dict)) if c]
