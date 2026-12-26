"""Draws one character picture with Cloudflare Workers AI (free daily allowance), and asks Gemini's picture check whether it is good enough to keep."""
import base64, json, os, subprocess, time, urllib.error, urllib.request, uuid
BASE = "https://api.cloudflare.com/client/v4"
TEXT, REF = "@cf/black-forest-labs/flux-1-schnell", "@cf/black-forest-labs/flux-2-klein-4b"


def _send(model, body, ctype):
    req = urllib.request.Request(f"{BASE}/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/{model}", data=body, method="POST",
                                 headers={"Authorization": f"Bearer {os.environ['CF_API_TOKEN']}", "content-type": ctype})
    with urllib.request.urlopen(req, timeout=180) as r:
        d = r.read()
        if "image/" in (r.headers.get("content-type") or ""): return d
    j = json.loads(d); return base64.b64decode((j.get("result") or {}).get("image") or j["image"])


def picture(prompt, dst, base=None):
    """base: picture of the same person to change. Returns True when dst was written."""
    for n in range(3):
        try:
            if base:
                b = uuid.uuid4().hex; p = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in (("prompt", prompt[:2000]), ("width", 864), ("height", 1152))]
                p += [f'--{b}\r\nContent-Disposition: form-data; name="input_image_0"; filename="ref.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + open(base, "rb").read() + b"\r\n", f"--{b}--\r\n".encode()]
                img = _send(REF, b"".join(p), f"multipart/form-data; boundary={b}")
            else: img = _send(TEXT, json.dumps({"prompt": prompt[:2000], "steps": 8}).encode(), "application/json")
            open(dst, "wb").write(img); return True
        except urllib.error.HTTPError as e: print("[cast] picture:", e.code, e.read().decode(errors="replace")[:160])
        except Exception as e: print("[cast] picture:", type(e).__name__, str(e)[:120])
        time.sleep(5 * (n + 1))
    return False


def small(src, dst, side=448):
    "reference pictures for FLUX.2 must be smaller than 512 x 512"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", f"scale={side}:{side}:force_original_aspect_ratio=decrease", "-q:v", "3", dst], check=True)


def check(pic, desc, base=None):
    """-> the three mandatory checks of the registry. No answer from Gemini = UNVERIFIED (then the picture is used today but not kept)."""
    from director import validate_images as V
    V.TOTAL_S = 300                            # one job never waits longer than this for a busy Gemini
    from PIL import Image
    shown = pic
    if base:                                   # both pictures side by side, so one question can compare them
        a, b = (Image.open(x).convert("RGB") for x in (base, pic)); h = 700; a, b = (i.resize((int(i.width * h / i.height), h)) for i in (a, b))
        s = Image.new("RGB", (a.width + b.width + 20, h), "white"); s.paste(a, (0, 0)); s.paste(b, (a.width + 20, 0)); shown = pic + ".pair.jpg"; s.save(shown, quality=88)
    ans, who = V.ask(shown, f"""You check a character reference picture for a children's cartoon.{' LEFT is the original character, RIGHT is the new version; judge the RIGHT one.' if base else ''}
Wanted character: "{desc}"
Answer true, false or null (cannot tell):
- "identity": the picture shows this character: right kind of person or animal, right age group, right hair, clothes and special marks{', and the RIGHT person has the same face as the LEFT one' if base else ''}
- "complete": exactly ONE character, whole body from head to feet inside the picture, no broken or extra arms, legs or fingers, a plain background (one light colour; a soft shadow under the feet is fine), no written text
- "style": soft hand-drawn 2D storybook illustration, not a photo and not 3D
Return ONLY JSON: {{"identity": ..., "complete": ..., "style": ..., "note": "short reason if something is wrong"}}""")
    g = lambda k: "UNVERIFIED" if not isinstance(ans, dict) or ans.get(k) is None else ("PASS" if ans[k] is True else "FAIL")
    ev = f"{who}: {(ans or {}).get('note', '') if isinstance(ans, dict) else 'no answer'}"[:200]
    return [dict(name="identity", result=g("identity"), evidence=ev), dict(name="opacity", result=g("complete"), evidence=ev), dict(name="style", result=g("style"), evidence=ev)]
