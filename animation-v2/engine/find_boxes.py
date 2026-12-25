"""Ask Gemini (free tier, the same key the story writer uses) for rough boxes of: characters, hanging cloth-like things, the window.
usage: GEMINI_API_KEY=... python3 find_boxes.py <picture.png> <out_boxes.json>
Boxes come back normalised 0-1000 as [ymin, xmin, ymax, xmax]; they are converted to picture pixels.
STATUS: UNVERIFIED - written from the public API description, never run against the real API (no key in the sandbox). Run it once on a test picture and look at regions overlay before trusting it."""
import sys, os, json, base64, time, urllib.request, cv2
pic, out = sys.argv[1:3]; im = cv2.imread(pic); H, W = im.shape[:2]
key = os.environ["GEMINI_API_KEY"]
MODELS = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-3.8-flash", "gemini-3.5-flash", "gemini-2.5-flash", "gemini-flash-lite-latest"] if m]   # same order as the live engine (engine_patch/gemini.py)
prompt = ("This is a cartoon scene. Return JSON only: {\"characters\":[box,...], \"cloths\":[{\"name\":str,\"box\":box}], \"window\":box or null}. "
          "characters = every person or animal. cloths = every cloth, towel, curtain, flag or hanging object that could sway in a breeze (not furniture, not shelves, not books). "
          "window = the main window or bright light opening. box = [ymin, xmin, ymax, xmax] with values 0-1000 of the picture size. Tight boxes.")
body = {"contents": [{"parts": [{"inline_data": {"mime_type": "image/png", "data": base64.b64encode(cv2.imencode(".png", im)[1].tobytes()).decode()}}, {"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.0}}
d = None; last = None
for model in MODELS:                                    # busy / quota used up / unknown model / bad answer -> next model
    for attempt in range(2):
        try:
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", "x-goog-api-key": key})
            with urllib.request.urlopen(req, timeout=60) as r: res = json.load(r)
            d = json.loads("".join(p.get("text", "") for p in res["candidates"][0]["content"]["parts"]))
            if not isinstance(d, dict): raise ValueError("answer is not a JSON object")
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
