"""
Creates one image per scene (out/scene_01.jpg, scene_02.jpg, ...) with Cloudflare Workers AI.

Character consistency:
  1. For every character in the script's CHARACTERS block, make one reference picture.
  2. Each scene is then drawn with FLUX.2 klein using those reference pictures, so faces,
     hair and clothes stay the same from scene to scene.
  3. If anything goes wrong, the scene falls back to the old text-only model (flux-1-schnell).
"""
import base64, json, os, re, subprocess, sys, time, urllib.request, urllib.error, uuid

payload = json.loads(os.environ.get("PAYLOAD") or "{}")
script = payload.get("script") or ""
clean = re.sub(r"[*#_]+", "", script)

prompts = [p.strip() for p in re.findall(r"^\s*Image prompt\s*:\s*(.+)$", clean, re.M | re.I)]
if not prompts:
    sys.exit("No image prompts found in the script")
print(f"Found {len(prompts)} image prompts")
# Redo mode (used by the Director's picture check): ONLY="3,5" redraws just those scenes, OVERRIDES=file.json gives corrected prompts
ONLY = {int(x) for x in os.environ.get("ONLY", "").replace(" ", "").split(",") if x}
if os.environ.get("OVERRIDES") and os.path.exists(os.environ["OVERRIDES"]):
    for k, v in json.load(open(os.environ["OVERRIDES"], encoding="utf-8")).items():
        if 1 <= int(k) <= len(prompts): prompts[int(k) - 1] = v

account = os.environ["CF_ACCOUNT_ID"]
token = os.environ["CF_API_TOKEN"]
BASE = os.environ.get("CF_API_BASE", "https://api.cloudflare.com/client/v4")
TEXT_MODEL = os.environ.get("IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")
REF_MODEL = os.environ.get("REF_IMAGE_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")
USE_REFS = os.environ.get("USE_REFS", "1") != "0"
W, H = 864, 1536  # 9:16, inside the model's 256-1920 limits


def api_url(model):
    return f"{BASE}/accounts/{account}/ai/run/{model}"


def decode_image(resp_bytes, content_type):
    """Workers AI answers with JSON {"result": {"image": base64}} or raw image bytes."""
    if "image/" in (content_type or ""):
        return resp_bytes
    data = json.loads(resp_bytes)
    img = (data.get("result") or {}).get("image") or data.get("image")
    if not img:
        raise RuntimeError("No image in response: " + json.dumps(data)[:300])
    return base64.b64decode(img)


def call_text(prompt, steps=6):
    body = json.dumps({"prompt": prompt[:2000], "steps": steps}).encode()
    req = urllib.request.Request(api_url(TEXT_MODEL), data=body, method="POST",
                                 headers={"Authorization": f"Bearer {token}", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return decode_image(r.read(), r.headers.get("content-type"))


def call_ref(prompt, ref_paths):
    """Multipart request: prompt + up to 4 reference pictures (input_image_0..3)."""
    boundary = uuid.uuid4().hex
    parts = []

    def field(name, value):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())

    field("prompt", prompt[:2000])
    field("width", W)
    field("height", H)
    for i, path in enumerate(ref_paths[:4]):
        with open(path, "rb") as f:
            data = f.read()
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="input_image_{i}"; '
                      f'filename="ref{i}.jpg"\r\nContent-Type: image/jpeg\r\n\r\n').encode() + data + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    body = b"".join(parts)
    req = urllib.request.Request(api_url(REF_MODEL), data=body, method="POST",
                                 headers={"Authorization": f"Bearer {token}",
                                          "content-type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return decode_image(r.read(), r.headers.get("content-type"))


def retry(fn, what, tries=3, wait=5):
    err = ""
    for attempt in range(1, tries + 1):
        try:
            return fn()
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}: {e.read().decode(errors='replace')[:300]}"
        except Exception as e:
            err = str(e)
        print(f"{what} attempt {attempt} failed: {err}")
        if attempt < tries:
            time.sleep(wait)
    return None


def shrink(src, dst, side=448):
    """Reference pictures must be smaller than 512x512."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf",
                    f"scale={side}:{side}:force_original_aspect_ratio=decrease", "-q:v", "3", dst], check=True)


def strip_names(p):
    # Remove "Name:" labels so the model doesn't write them on the image
    p = re.sub(r"\b[A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)?:\s+", "", p)
    return p + " No text, no letters, no names, no watermark, no signature."


os.makedirs("out", exist_ok=True)

# ---------- 1. characters and their reference pictures ----------
chars = []  # (name, description)
m = re.search(r"CHARACTERS\s*:?\s*\n(.*?)\n\s*STYLE\s*:", clean, re.S | re.I)
style = ""
sm = re.search(r"^\s*STYLE\s*:\s*(.+)$", clean, re.M | re.I)
if sm:
    style = sm.group(1).strip()
if m:
    for line in m.group(1).splitlines():
        line = line.strip(" -•\t")
        if ":" in line:
            name, desc = line.split(":", 1)
            if name.strip() and len(desc.strip()) > 15:
                chars.append((name.strip(), desc.strip()))
chars = chars[:4]
print("Characters:", [c[0] for c in chars])

refs = {}  # name -> path of the small reference picture
if USE_REFS and chars:
    for idx, (name, desc) in enumerate(chars):
        if (ONLY or os.environ.get("CAST") == "1") and os.path.exists(f"out/ref_{idx}.jpg"):      # redo mode, or the cast was chosen from the character library: keep these pictures
            refs[name] = f"out/ref_{idx}.jpg"; continue
        p = (f"Character reference picture. {desc} Full body, standing, facing the viewer, "
             f"plain light neutral background, only this one character. {style} No text, no letters, no watermark.")
        img = retry(lambda: call_text(p, steps=8), f"Reference {name}")
        if img:
            big, small = f"out/ref_{idx}_big.jpg", f"out/ref_{idx}.jpg"
            with open(big, "wb") as f:
                f.write(img)
            try:
                shrink(big, small)
                refs[name] = small
                print(f"Reference for {name}: ready")
            except Exception as e:
                print(f"Reference for {name} could not be resized: {e}")
else:
    print("Reference pictures are switched off or no characters were found; using text-only images")


def scene_characters(prompt):
    """Which characters appear in this scene prompt? (descriptions are copied word-for-word)"""
    low = prompt.lower()
    found = []
    for name, desc in chars:
        if name not in refs:
            continue
        key = desc.lower()[:28]
        if key in low or re.search(r"\b" + re.escape(name.lower()) + r"\b", low):
            found.append(name)
    return found


# ---------- 2. scene images ----------
used_refs = 0
for i, prompt in enumerate(prompts, 1):
    if ONLY and i not in ONLY: continue
    img = None
    if os.getenv("STUDIO_STRICT_VISUALS") == "yes":
        prompt = ("Portrait composition, complete visible heads and hair with generous top and side margins. Correct anatomy, exactly two arms and hands per person where visible, no duplicated limbs. " + prompt)
    present = scene_characters(prompt)
    if present:
        lines = [f"Image {k} shows {n}." for k, n in enumerate(present)]
        ref_prompt = (" ".join(lines) + " Draw the scene below. Every character must look exactly like their "
                      "reference picture: same face, hair, skin tone, clothes and colours. "
                      + strip_names(prompt))
        img = retry(lambda: call_ref(ref_prompt, [refs[n] for n in present]), f"Scene {i} (with references)", tries=2)
        if img:
            used_refs += 1
    if not img:
        img = retry(lambda: call_text(strip_names(prompt)), f"Scene {i} (text only)")
    if not img:
        sys.exit(f"Scene {i} failed")
    with open(f"out/scene_{i:02d}.jpg", "wb") as f:
        f.write(img)
    print(f"Scene {i}: saved ({'references' if img and present and used_refs else 'text only'})")

print(f"Done: {used_refs}/{len(prompts)} scenes used character references")

