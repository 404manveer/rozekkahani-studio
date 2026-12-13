"""
Creates one image per scene (out/scene_01.jpg, scene_02.jpg, ...)
from the script's "Image prompt:" lines, using Cloudflare Workers AI.
"""
import base64, json, os, re, sys, time, urllib.request, urllib.error

payload = json.loads(os.environ.get("PAYLOAD") or "{}")
script = payload.get("script") or ""
story_id = payload.get("id") or "story"

clean = re.sub(r"[*#_]+", "", script)
prompts = [p.strip() for p in re.findall(r"^\s*Image prompt\s*:\s*(.+)$", clean, re.M | re.I)]
if not prompts:
    sys.exit("No image prompts found in the script")
print(f"Found {len(prompts)} image prompts")

account = os.environ["CF_ACCOUNT_ID"]
token = os.environ["CF_API_TOKEN"]
model = os.environ.get("IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")
url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"

os.makedirs("out", exist_ok=True)
for i, prompt in enumerate(prompts, 1):
        # Remove "Name:" labels (e.g. "Maya: ", "Stray Puppy: ") so the model doesn't write them on the image
    prompt = re.sub(r"\b[A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)?:\s+", "", prompt)
    prompt += " No text, no letters, no names, no watermark, no signature."
    body = json.dumps({"prompt": prompt[:2000], "steps": 6}).encode("utf-8")
    for attempt in (1, 2, 3):
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={"Authorization": f"Bearer {token}", "content-type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.load(r)
            img = (data.get("result") or {}).get("image")
            if not img:
                raise RuntimeError("No image in response: " + json.dumps(data)[:300])
            with open(f"out/scene_{i:02d}.jpg", "wb") as f:
                f.write(base64.b64decode(img))
            print(f"Scene {i}: saved")
            break
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}: {e.read().decode()[:300]}"
        except Exception as e:
            err = str(e)
        print(f"Scene {i} attempt {attempt} failed: {err}")
        if attempt == 3:
            sys.exit(f"Scene {i} failed after 3 attempts")
        time.sleep(5)
