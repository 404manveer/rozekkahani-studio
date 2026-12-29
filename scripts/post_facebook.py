"""
Publishes out/final.mp4 as a Reel on the Dadi Ki Kahani Facebook Page,
using Meta's Reels Publishing API:
  1) start an upload session  2) upload the file  3) publish  4) wait until it's live
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seo_pack

VERSION = "v26.0"
GRAPH = f"https://graph.facebook.com/{VERSION}"

page_id = os.environ["FB_PAGE_ID"].strip()
token = os.environ["FB_PAGE_TOKEN"].strip()
payload = json.loads(os.environ.get("PAYLOAD") or "{}")
caption = ((seo_pack.load("facebook") or {}).get("caption") or payload.get("caption") or payload.get("title") or "").strip()
# Transparency note for viewers (Meta also gets the AI flag below)
AI_NOTE = "\U0001F916 AI-assisted story"
if AI_NOTE not in caption:
    caption = (caption + "\n\n" + AI_NOTE).strip()
video_path = "out/final.mp4"

def call(method, url, data=None, headers=None, body=None, soft=False):
    """Small helper; never prints the token."""
    headers = dict(headers or {})
    if data is not None:
        body = urllib.parse.urlencode(data).encode("utf-8")
        headers["content-type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if soft:
            return {"error": e.read().decode()[:500]}
        where = url.split("?")[0]
        sys.exit(f"Facebook error {e.code} at {where}: {e.read().decode()[:500]}")

# 1) Start an upload session
start = call("POST", f"{GRAPH}/{page_id}/video_reels",
             data={"upload_phase": "start", "access_token": token})
video_id = start.get("video_id")
if not video_id:
    sys.exit("Could not start upload: " + json.dumps(start)[:300])
print("Upload session started, video_id:", video_id)

# 2) Upload the video file
with open(video_path, "rb") as f:
    data = f.read()
up = call("POST", f"https://rupload.facebook.com/video-upload/{VERSION}/{video_id}",
          headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(len(data))},
          body=data)
if not up.get("success"):
    sys.exit("Upload failed: " + json.dumps(up)[:300])
print(f"Uploaded {len(data) / 1e6:.1f} MB")

# 3) Publish it as a Reel with the story caption
finish = {
    "upload_phase": "finish",
    "video_id": video_id,
    "video_state": "PUBLISHED",
    "description": caption,
    "is_ai_generated": "true",  # Meta "AI info" label: our narration is a realistic AI voice
    "access_token": token,
}
pub = call("POST", f"{GRAPH}/{page_id}/video_reels", data=finish, soft=True)
if "error" in pub:
    print("Publish with AI label failed, retrying without it:", pub["error"][:200])
    finish.pop("is_ai_generated")
    pub = call("POST", f"{GRAPH}/{page_id}/video_reels", data=finish)
    pub["ai_label_missing"] = True
if not pub.get("success"):
    sys.exit("Publish failed: " + json.dumps(pub)[:300])
print("Publish requested, waiting for Facebook to process...")

# 4) Wait until Facebook finishes processing (up to ~6 minutes)
link = f"https://www.facebook.com/reel/{video_id}"
state = "processing"
for _ in range(36):
    time.sleep(10)
    st = call("GET", f"{GRAPH}/{video_id}?" + urllib.parse.urlencode(
        {"fields": "status,permalink_url", "access_token": token}))
    status = st.get("status") or {}
    publishing = (status.get("publishing_phase") or {}).get("status")
    processing = (status.get("processing_phase") or {}).get("status")
    print("Status:", status.get("video_status"), "| processing:", processing, "| publishing:", publishing)
    if "error" in (status.get("video_status"), processing, publishing):
        sys.exit("Facebook processing error: " + json.dumps(status)[:500])
    if st.get("permalink_url"):
        p = st["permalink_url"]
        link = p if p.startswith("http") else "https://www.facebook.com" + p
    if publishing == "complete":
        state = "live"
        break

def set_cover():
    """our own cover as the preferred picture of the Reel. -> note for the owner; the Reel is already online, so nothing here may stop the job"""
    pic = seo_pack.cover()
    if not pic:
        return ""
    line = "----dadikikahani" + os.urandom(8).hex(); field = lambda k, v: f'--{line}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    body = field("access_token", token) + field("is_preferred", "true") + f'--{line}\r\nContent-Disposition: form-data; name="source"; filename="cover.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + pic + f"\r\n--{line}--\r\n".encode()
    try:
        r = call("POST", f"{GRAPH}/{video_id}/thumbnails", headers={"content-type": f"multipart/form-data; boundary={line}"}, body=body, soft=True)
    except Exception as e:
        r = {"error": type(e).__name__}
    if r.get("success"):
        return "\n\U0001F5BC\ufe0f Own cover set."
    print("cover refused:", str(r.get("error"))[:300])
    return "\n\u26a0\ufe0f Facebook did not take our cover, it shows its own picture."

cover_note = set_cover()
os.makedirs("out", exist_ok=True)
with open("out/post_result.txt", "w", encoding="utf-8") as f:
    if state == "live":
        f.write(f"✅ Posted on Facebook!\n{link}")
    else:
        f.write(f"📤 Uploaded. Facebook is still processing it, so it should appear in a few minutes.\n{link}")
    if pub.get("ai_label_missing"):
        f.write("\n\u26a0\ufe0f AI label could not be set automatically. Add it in the Reel's settings.")
    f.write(cover_note)
print("Done:", state, link)
