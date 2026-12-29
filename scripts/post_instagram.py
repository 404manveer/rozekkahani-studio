"""
Publishes out/final.mp4 as a Reel on the Instagram account linked to the Page (Dadi Ki Kahani),
using Meta's Instagram Content Publishing API:
  1) find the Instagram account linked to the Page
  2) make a clean copy of the video, create a Reels container and upload the file directly
  3) wait until processed; if Instagram refuses it (often error 2207076), wait and try again with a NEW container
     and another clean copy (see PLAN); the last try lets Instagram fetch the Facebook Reel's link
  4) publish
"--test" = upload and processing only, for every copy: NOTHING is published.
Never prints the token. Writes a short result to out/ig_result.txt.
"""
import json, os, shutil, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seo_pack

VERSION = "v26.0"
GRAPH = f"https://graph.facebook.com/{VERSION}"

page_id = os.environ["FB_PAGE_ID"].strip()
token = os.environ["FB_PAGE_TOKEN"].strip()
payload = json.loads(os.environ.get("PAYLOAD") or "{}")
caption = ((seo_pack.load("instagram") or {}).get("caption") or payload.get("caption") or payload.get("title") or "").strip()
AI_NOTE = "\U0001F916 AI-assisted story"
if AI_NOTE not in caption:
    caption = (caption + "\n\n" + AI_NOTE).strip()
caption = caption[:2200]
video_path = "out/final.mp4"
os.makedirs("out", exist_ok=True)

def result(text):
    with open("out/ig_result.txt", "w", encoding="utf-8") as f:
        f.write(text)
    print(text)

def call(method, url, data=None, headers=None, body=None, soft=False):
    headers = dict(headers or {})
    if data is not None:
        body = urllib.parse.urlencode(data).encode("utf-8")
        headers["content-type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        msg = e.read().decode()[:500]
        if soft:
            return {"error": msg}
        result(f"\u274c Instagram error {e.code} at {url.split('?')[0]}: {msg}")
        sys.exit(1)

def wait_finished(creation_id):
    """Returns (ok, last_status_json)."""
    st = {}
    for _ in range(36):
        time.sleep(10)
        st = call("GET", f"{GRAPH}/{creation_id}?" + urllib.parse.urlencode(
            {"fields": "status_code,status", "access_token": token}), soft=True)
        code = st.get("status_code")
        print("Status:", code, (st.get("status") or "")[:120])
        if code == "FINISHED":
            return True, st
        if code in ("ERROR", "EXPIRED") or "error" in st:
            return False, st
    return False, {"status": "still processing after 6 minutes"}

cover_url = os.environ.get("COVER_URL", "").strip()          # our own cover (scripts/publish_cover.sh); it wins over thumb_offset
if not cover_url.startswith("https://"):
    cover_url = ""

def make_container(extra):
    container = {"media_type": "REELS", "caption": caption, "share_to_feed": "true",
                 "is_ai_generated": "true", "access_token": token}
    container.update(extra)
    cover = os.environ.get("COVER_MS", "").strip()           # evening parts start black: scripts/cover.py chooses a better frame
    if cover.isdigit():
        container["thumb_offset"] = cover
    if cover_url:
        container["cover_url"] = cover_url
    c = call("POST", f"{GRAPH}/{ig_id}/media", data=container, soft=True)
    missing = False
    if "error" in c and container.pop("cover_url", None):
        print("Container with our own cover failed, retrying without it:", c["error"][:200])
        c = call("POST", f"{GRAPH}/{ig_id}/media", data=container, soft=True)
    if "error" in c and container.pop("thumb_offset", None):
        print("Container with a chosen cover failed, retrying without it:", c["error"][:200])
        c = call("POST", f"{GRAPH}/{ig_id}/media", data=container, soft=True)
    if "error" in c:
        print("Container with AI label failed, retrying without it:", c["error"][:200])
        container.pop("is_ai_generated")
        c = call("POST", f"{GRAPH}/{ig_id}/media", data=container, soft=True)
        missing = True
    return c, missing

# 1) Instagram account linked to the Page
info = call("GET", f"{GRAPH}/{page_id}?" + urllib.parse.urlencode(
    {"fields": "instagram_business_account", "access_token": token}))
ig_id = (info.get("instagram_business_account") or {}).get("id")
if not ig_id:
    result("\u26a0\ufe0f No Instagram account is linked to the Page, so Instagram was skipped.")
    sys.exit(0)

TEST = "--test" in sys.argv

# name -> (size, x264 profile, video bitrate, audio rate). The sound always ends a little BEFORE the picture and has clean timestamps.
COPIES = {"720p": ("720:1280", "main", "2500k", 44100), "1080p": ("1080:1920", "high", "5000k", 48000), "720p-48k": ("720:1280", "high", "2500k", 48000)}
# Test of 27 Dec 2026: Instagram accepted a file and refused the very same file six minutes later, so a refusal says little about the file: try again.
PLAN = [("720p", 0), ("720p-48k", 30), ("720p", 60), ("720p-48k", 120), ("1080p", 120), ("720p", 240)]      # (copy, seconds to wait before this try)


def make_copy(name):
    """A plain MP4 that Instagram can read; the original file if ffmpeg is missing or fails."""
    out = f"out/ig_{name}.mp4"
    if os.path.exists(out):
        return out
    if not shutil.which("ffmpeg"):
        print("ffmpeg is missing: sending the original file"); return video_path
    size, prof, rate, hz = COPIES[name]
    run = lambda *a: subprocess.run(["ffmpeg", "-y", "-v", "error", *a], check=True)
    try:
        run("-i", video_path, "-an", "-vf", f"scale={size},setsar=1,fps=30", "-c:v", "libx264", "-preset", "veryfast", "-profile:v", prof, "-pix_fmt", "yuv420p",
            "-b:v", rate, "-maxrate", rate, "-bufsize", "8M", "-g", "60", "-keyint_min", "60", "-sc_threshold", "0", "-bf", "0", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "out/ig_v.mp4")
        vd = float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", "out/ig_v.mp4"], text=True).strip().strip(","))
        run("-i", video_path, "-vn", "-af", f"aresample={hz}:async=1:first_pts=0,aformat=sample_fmts=s16:channel_layouts=stereo", "-t", f"{vd - 0.15:.3f}", "out/ig_a.wav")
        run("-i", "out/ig_v.mp4", "-i", "out/ig_a.wav", "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", str(hz), "-ac", "2", "-map_metadata", "-1", "-movflags", "+faststart", out)
        return out
    except Exception as e:
        print("clean copy failed, sending the original file:", type(e).__name__); return video_path


def upload(path):
    """New container + direct upload. Returns (container id or None, finished?, what Instagram said, ai label missing)."""
    c, no_label = make_container({"upload_type": "resumable"})
    cid = c.get("id")
    if not cid:
        return None, False, c, no_label
    with open(path, "rb") as f:
        data = f.read()
    up = call("POST", f"https://rupload.facebook.com/ig-api-upload/{VERSION}/{cid}",
              headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(len(data))}, body=data, soft=True)
    print(f"Uploaded {len(data)/1e6:.1f} MB directly:", json.dumps(up)[:200])
    if not up.get("success"):
        return cid, False, up, no_label
    fine, last = wait_finished(cid)
    return cid, fine, last, no_label


if TEST:
    lines = []
    for name, pause in PLAN:
        time.sleep(min(pause, 60))
        _, fine, said, _ = upload(make_copy(name))
        lines.append(f"{name}: {'accepted' if fine else 'REFUSED ' + json.dumps(said)[:160]}"); print(lines[-1])
    result("\U0001F50E Instagram test (nothing was published)\n" + "\n".join(lines))
    sys.exit(0)

creation_id, ai_label_missing, ok, st, used = None, False, False, {}, ""
for n, (name, pause) in enumerate(PLAN, 1):
    if n == 4 and cover_url:
        cover_url = ""; print("Three refusals: the next tries go without our own cover")      # the reel is more important than its cover
    if pause:
        print(f"Waiting {pause}s before try {n}"); time.sleep(pause)
    try:
        creation_id, ok, st, ai_label_missing = upload(make_copy(name))
    except Exception as e:
        ok, st = False, {"error": f"{type(e).__name__}: {e}"[:200]}
    print(f"Try {n} ({name}):", "accepted" if ok else json.dumps(st)[:300])
    if ok:
        used = f"{name}, try {n}"
        break

# last try: let Instagram fetch the Facebook Reel's link
if not ok:
    source = None
    # NO_FB_LINK=1 (manual posts of an older video): the newest Facebook Reel could be a different story, so never use its link
    for _ in range(0 if os.environ.get("NO_FB_LINK") == "1" else 12):
        reels = call("GET", f"{GRAPH}/{page_id}/video_reels?" + urllib.parse.urlencode(
            {"fields": "id,source,created_time", "limit": "1", "access_token": token}), soft=True)
        items = reels.get("data") or []
        if items and items[0].get("source"):
            source = items[0]["source"]
            break
        time.sleep(10)
    if source:
        c, ai_label_missing = make_container({"video_url": source})
        creation_id = c.get("id")
        if creation_id:
            ok, st = wait_finished(creation_id)
    if not ok:
        result(f"\u274c Instagram refused the video ({len(PLAN)} tries and the Facebook link). Facebook is not affected. Instagram said: " + json.dumps(st)[:300])
        sys.exit(1)
    used = "Facebook link"
print("Accepted:", used)

# 3) Publish
pub = call("POST", f"{GRAPH}/{ig_id}/media_publish",
           data={"creation_id": creation_id, "access_token": token})
media_id = pub.get("id")
if not media_id:
    result("\u274c Instagram publish failed: " + json.dumps(pub)[:300])
    sys.exit(1)
link = "https://www.instagram.com/"
m = call("GET", f"{GRAPH}/{media_id}?" + urllib.parse.urlencode(
    {"fields": "permalink", "access_token": token}), soft=True)
if m.get("permalink"):
    link = m["permalink"]
text = f"\u2705 Posted on Instagram!\n{link}"
if ai_label_missing:
    text += "\n\u26a0\ufe0f AI label could not be set automatically. Add it in the Reel's settings."
result(text)
