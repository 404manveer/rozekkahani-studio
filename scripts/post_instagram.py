"""
Publishes out/final.mp4 as a Reel on the Roz Ek Kahani Instagram account
(rozekkahani.official), using Meta's Instagram Content Publishing API:
  1) find the Instagram account linked to the Page
  2) create a Reels container and upload OUR OWN video file directly (resumable upload);
     if that fails, fall back to the old way (Instagram fetches the Facebook Reel's link)
  3) wait until processed 4) publish
Never prints the token. Writes a one-line result to out/ig_result.txt.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

VERSION = "v26.0"
GRAPH = f"https://graph.facebook.com/{VERSION}"

page_id = os.environ["FB_PAGE_ID"].strip()
token = os.environ["FB_PAGE_TOKEN"].strip()
payload = json.loads(os.environ.get("PAYLOAD") or "{}")
caption = (payload.get("caption") or payload.get("title") or "").strip()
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

def make_container(extra):
    container = {"media_type": "REELS", "caption": caption, "share_to_feed": "true",
                 "is_ai_generated": "true", "access_token": token}
    container.update(extra)
    c = call("POST", f"{GRAPH}/{ig_id}/media", data=container, soft=True)
    missing = False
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

creation_id, ai_label_missing, ok, st = None, False, False, {}

# 2a) Preferred: resumable upload of our own file
try:
    c, ai_label_missing = make_container({"upload_type": "resumable"})
    cid = c.get("id")
    if not cid:
        raise RuntimeError("no container: " + json.dumps(c)[:300])
    with open(video_path, "rb") as f:
        data = f.read()
    up = call("POST", f"https://rupload.facebook.com/ig-api-upload/{VERSION}/{cid}",
              headers={"Authorization": f"OAuth {token}", "offset": "0",
                       "file_size": str(len(data))}, body=data, soft=True)
    print(f"Uploaded {len(data)/1e6:.1f} MB directly:", json.dumps(up)[:200])
    if not up.get("success"):
        raise RuntimeError("upload: " + json.dumps(up)[:300])
    ok, st = wait_finished(cid)
    creation_id = cid
    if not ok:
        print("Direct upload was not accepted:", json.dumps(st)[:300])
except Exception as e:
    print("Direct upload route failed:", str(e)[:300])

# 2b) Fallback: let Instagram fetch the Facebook Reel's link
if not ok:
    source = None
    for _ in range(12):
        reels = call("GET", f"{GRAPH}/{page_id}/video_reels?" + urllib.parse.urlencode(
            {"fields": "id,source,created_time", "limit": "1", "access_token": token}), soft=True)
        items = reels.get("data") or []
        if items and items[0].get("source"):
            source = items[0]["source"]
            break
        time.sleep(10)
    if not source:
        result("\u274c Instagram: direct upload failed and no Facebook video link was available: " + json.dumps(st)[:250])
        sys.exit(1)
    c, ai_label_missing = make_container({"video_url": source})
    creation_id = c.get("id")
    if not creation_id:
        result("\u274c Could not create Instagram container: " + json.dumps(c)[:300])
        sys.exit(1)
    ok, st = wait_finished(creation_id)
    if not ok:
        result("\u274c Instagram could not process the video (both routes tried): " + json.dumps(st)[:300])
        sys.exit(1)

# 3) Publish
pub = call("POST", f"{GRAPH}/{ig_id}/media_publish",
           data={"creation_id": creation_id, "access_token": token})
media_id = pub.get("id")
if not media_id:
    result("\u274c Instagram publish failed: " + json.dumps(pub)[:300])
    sys.exit(1)
link = "https://www.instagram.com/rozekkahani.official/"
m = call("GET", f"{GRAPH}/{media_id}?" + urllib.parse.urlencode(
    {"fields": "permalink", "access_token": token}), soft=True)
if m.get("permalink"):
    link = m["permalink"]
text = f"\u2705 Posted on Instagram!\n{link}"
if ai_label_missing:
    text += "\n\u26a0\ufe0f AI label could not be set automatically. Add it in the Reel's settings."
result(text)
