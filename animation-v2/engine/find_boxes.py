"""Ask Gemini (free tier, the same key the story writer uses) for rough boxes of: characters, hanging cloth-like things, the window.
usage: GEMINI_API_KEY=... python3 find_boxes.py <picture.png> <out_boxes.json>
Boxes come back normalised 0-1000 as [ymin, xmin, ymax, xmax]; they are converted to picture pixels.
STATUS: used on real stories since 27 Dec 2026; the big models answered as asked, the small ones in other shapes (see tidy)."""
import sys, os, json, base64, time, urllib.request, cv2
pic, out = sys.argv[1:3]; im = cv2.imread(pic); H, W = im.shape[:2]
key = os.environ["GEMINI_API_KEY"]
MODELS = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-3.8-flash", "gemini-3.5-flash", "gemini-2.5-flash", "gemini-flash-lite-latest"] if m]   # same order as the live engine (engine_patch/gemini.py)
prompt = ("This is a cartoon scene. Return JSON only: {\"characters\":[box,...], \"cloths\":[{\"name\":str,\"box\":box}], \"window\":box or null}. "
          "characters = every person or animal. cloths = every cloth, towel, curtain, flag or hanging object that could sway in a breeze (not furniture, not shelves, not books). "
          "window = the main window or bright light opening. box = [ymin, xmin, ymax, xmax] with values 0-1000 of the picture size. Tight boxes.")
body = {"contents": [{"parts": [{"inline_data": {"mime_type": "image/png", "data": base64.b64encode(cv2.imencode(".png", im)[1].tobytes()).decode()}}, {"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.0}}
CLOTH = ("cloth", "towel", "curtain", "flag", "saree", "sari", "dupatta", "shawl", "scarf", "sheet", "banner", "laundry", "fabric", "hanging")
def tidy(a):
    """The smaller Gemini models answer in other shapes: a bare list, {"box_2d": ..., "label": ...} items, a list as cloth. Bring all of them to {characters, cloths, window}; a broken box is dropped, never guessed."""
    def box(x):
        if isinstance(x, dict): x = next((x[k] for k in ("box", "box_2d", "bbox", "bounding_box") if k in x), None)
        try: v = [float(t) for t in x]
        except (TypeError, ValueError): return None
        return v if len(v) == 4 and all(0 <= t <= 1000 for t in v) and v[2] - v[0] >= 5 and v[3] - v[1] >= 5 else None
    name = lambda x: str(x.get("name") or x.get("label") or "") if isinstance(x, dict) else ""
    if isinstance(a, list) and len(a) == 1 and isinstance(a[0], dict) and ({"characters", "cloths", "window"} & set(a[0])): a = a[0]
    if isinstance(a, list):
        g = dict(characters=[], cloths=[], window=None)
        for x in a:
            n = name(x).lower()
            if "window" in n or "light opening" in n: g["window"] = g["window"] or x
            elif any(c in n for c in CLOTH): g["cloths"].append(x)
            elif n: g["characters"].append(x)
        if not (g["characters"] or g["cloths"] or g["window"]): raise ValueError("list without labels")
        a = g
    if not isinstance(a, dict): raise ValueError("answer is not usable")
    w = a.get("window"); w = w[0] if isinstance(w, list) and w and isinstance(w[0], (dict, list)) else w
    many = lambda v: v if isinstance(v, list) else [v] if v else []
    return dict(characters=[b for b in map(box, many(a.get("characters"))) if b], cloths=[dict(name=name(c) or f"cloth{i}", box=box(c)) for i, c in enumerate(many(a.get("cloths"))) if box(c)], window=box(w))
d = None; last = None
for model in MODELS:                                    # busy / quota used up / unknown model / bad answer -> next model
    for attempt in range(2):
        try:
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", "x-goog-api-key": key})
            with urllib.request.urlopen(req, timeout=60) as r: res = json.load(r)
            d = json.loads("".join(p.get("text", "") for p in res["candidates"][0]["content"]["parts"]))
            d = tidy(d)
            break
        except urllib.error.HTTPError as e:
            last = e; d = None; print(f"[boxes] {model}: HTTP {e.code}", file=sys.stderr)
            if e.code in (500, 503) and attempt == 0: time.sleep(8); continue
            break
        except Exception as e: last = e; d = None; print(f"[boxes] {model}: {type(e).__name__}", file=sys.stderr); break
    if d is not None: print("[boxes] answered by", model); break
if d is None: sys.exit(f"no Gemini model answered: {type(last).__name__}")
px = lambda b: [int(b[1] / 1000 * W), int(b[0] / 1000 * H), int(b[3] / 1000 * W), int(b[2] / 1000 * H)]
res = dict(characters=[px(b) for b in (d.get("characters") or [])], cloths={(c.get("name") or f"cloth{i}").replace(" ", "_") + f"_{i}": px(c["box"]) for i, c in enumerate(d.get("cloths") or [])},
           window=px(d["window"]) if d.get("window") else None, from_vision=True)
json.dump(res, open(out, "w"), indent=1); print("boxes:", {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in res.items()})
