"""
Publishes out/final.mp4 as a Reel on the Roz Ek Kahani Instagram account
(rozekkahani.official), using Meta's Instagram Content Publishing API:
  1) find the Instagram account linked to the Page
  2) get the video link from the Facebook Reel just posted
  3) create a Reels container from that link (AI label on)  4) wait until processed  5) publish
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
caption = caption[:2200]  # Instagram caption limit
video_path = "out/final.mp4"
os.makedirs("out", exist_ok=True)


def result(text):
    with open("out/ig_result.txt", "w", encoding="utf-8") as f:
        f.write(text)
    print(text)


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
        msg = e.read().decode()[:500]
        if soft:
            return {"error": msg}
        result(f"\u274c Instagram error {e.code} at {url.split('?')[0]}: {msg}")
        sys.exit(1)


# 1) Instagram account linked to the Page
info = call("GET", f"{GRAPH}/{page_id}?" + urllib.parse.urlencode(
    {"fields": "instagram_business_account", "access_token": token}))
ig_id = (info.get("instagram_business_account") or {}).get("id")
if not ig_id:
    result("\u26a0\ufe0f No Instagram account is linked to the Page, so Instagram was skipped.")
    sys.exit(0)

# 2) Get a public link to the same video from the Facebook Reel we just posted
#    (Instagram fetches the video from this link itself; no direct upload needed)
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
    result("\u274c Could not get the video link from Facebook, so Instagram was skipped.")
    sys.exit(1)
print("Got the Facebook video link")

# 3) Create a Reels container with the AI label
container = {
    "media_type": "REELS",
    "video_url": source,
    "caption": caption,
    "share_to_feed": "true",
    "is_ai_generated": "true",  # Meta "AI info" label: our narration is a realistic AI voice
    "access_token": token,
}
c = call("POST", f"{GRAPH}/{ig_id}/media", data=container, soft=True)
ai_label_missing = False
if "error" in c:
    print("Container with AI label failed, retrying without it:", c["error"][:200])
    container.pop("is_ai_generated")
    c = call("POST", f"{GRAPH}/{ig_id}/media", data=container)
    ai_label_missing = True
creation_id = c.get("id")
if not creation_id:
    result("\u274c Could not create Instagram container: " + json.dumps(c)[:300])
    sys.exit(1)
print("Container created:", creation_id)

# 4) Wait until Instagram has processed it (up to ~6 minutes)
status = "IN_PROGRESS"
for _ in range(36):
    time.sleep(10)
    st = call("GET", f"{GRAPH}/{creation_id}?" + urllib.parse.urlencode(
        {"fields": "status_code,status", "access_token": token}))
    status = st.get("status_code")
    print("Status:", status)
    if status == "FINISHED":
        break
    if status in ("ERROR", "EXPIRED"):
        result("\u274c Instagram could not process the video: " + json.dumps(st)[:300])
        sys.exit(1)
if status != "FINISHED":
    result("\u274c Instagram is still processing after 6 minutes; not published.")
    sys.exit(1)

# 5) Publish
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
