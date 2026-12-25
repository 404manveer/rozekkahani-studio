"""Ask Gemini (free tier, the same key the story writer uses) for rough boxes of: characters, hanging cloth-like things, the window.
usage: GEMINI_API_KEY=... python3 find_boxes.py <picture.png> <out_boxes.json>
Boxes come back normalised 0-1000 as [ymin, xmin, ymax, xmax]; they are converted to picture pixels.
STATUS: UNVERIFIED - written from the public API description, never run against the real API (no key in the sandbox). Run it once on a test picture and look at regions overlay before trusting it."""
import sys, os, json, base64, urllib.request, cv2
pic, out = sys.argv[1:3]; im = cv2.imread(pic); H, W = im.shape[:2]
key = os.environ["GEMINI_API_KEY"]; model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
prompt = ("This is a cartoon scene. Return JSON only: {\"characters\":[box,...], \"cloths\":[{\"name\":str,\"box\":box}], \"window\":box or null}. "
          "characters = every person or animal. cloths = every cloth, towel, curtain, flag or hanging object that could sway in a breeze (not furniture, not shelves, not books). "
          "window = the main window or bright light opening. box = [ymin, xmin, ymax, xmax] with values 0-1000 of the picture size. Tight boxes.")
body = {"contents": [{"parts": [{"inline_data": {"mime_type": "image/png", "data": base64.b64encode(cv2.imencode(".png", im)[1].tobytes()).decode()}}, {"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.0}}
req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json", "x-goog-api-key": key})
txt = json.load(urllib.request.urlopen(req, timeout=120))["candidates"][0]["content"]["parts"][0]["text"]
d = json.loads(txt)
px = lambda b: [int(b[1] / 1000 * W), int(b[0] / 1000 * H), int(b[3] / 1000 * W), int(b[2] / 1000 * H)]
res = dict(characters=[px(b) for b in d.get("characters", [])], cloths={(c.get("name") or f"cloth{i}").replace(" ", "_") + f"_{i}": px(c["box"]) for i, c in enumerate(d.get("cloths", []))},
           window=px(d["window"]) if d.get("window") else None, from_vision=True)
json.dump(res, open(out, "w"), indent=1); print("boxes:", {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in res.items()})
