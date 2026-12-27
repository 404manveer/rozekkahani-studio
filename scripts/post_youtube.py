"""
Publishes out/final.mp4 as a YouTube Short on the channel "Dadi ki Kahani", through the owner's free Buffer account.
Why Buffer: YouTube locks uploads of new, unaudited API projects as private; Buffer is an approved YouTube client with a free API.
Free plan limit: 2 posts per YouTube channel in 24 hours = one morning and one evening reel, so there is NO blind retry after a post was created.
Needs the GitHub secret BUFFER_API_KEY (made by the owner). Without it YouTube is skipped and nothing else changes.
usage: post_youtube.py morning|evening [--check]      --check: only look for the channel, upload and publish nothing
Never prints the key. Writes a short result to out/yt_result.txt.
"""
import base64, json, os, re, sys, time, urllib.error, urllib.request

KIND = "evening" if "evening" in sys.argv else "morning"
KEY = os.environ.get("BUFFER_API_KEY", "").strip()
API, UPLOAD = "https://api.buffer.com", "https://uploads.buffer.com/uploads"
VIDEO = "out/final.mp4"
# YouTube asks every creator to declare this truthfully: gentle children's cartoons = yes, the horror serial = no. Change with the repo variable YT_MORNING_FOR_KIDS.
FOR_KIDS = KIND == "morning" and os.environ.get("YT_MORNING_FOR_KIDS", "true").strip().lower() != "false"
CATEGORY = "1" if KIND == "morning" else "24"      # Film & Animation / Entertainment
os.makedirs("out", exist_ok=True)


def result(text, code=0):
    with open("out/yt_result.txt", "w", encoding="utf-8") as f:
        f.write(text)
    print(text); sys.exit(code)


def http(url, body, headers, timeout=600):
    req = urllib.request.Request(url, data=body, method="POST", headers={"Authorization": f"Bearer {KEY}", "User-Agent": "dadi-ki-kahani-studio", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='replace')[:250]}")


def ask(query, **variables):
    d = http(API, json.dumps({"query": query, "variables": variables}).encode(), {"Content-Type": "application/json"}, 60)
    if d.get("errors"):
        raise RuntimeError("; ".join(e.get("message", "?") for e in d["errors"])[:250])
    return d["data"]


def words(payload):
    "title (at most 100 characters) and description for YouTube"
    title = re.sub(r"[<>]", "", re.sub(r"\s+", " ", payload.get("title") or "")).strip() or "Dadi Ki Kahani"
    caption = re.sub(r"[<>]", "", payload.get("caption") or title).strip()
    if len(title) > 90:
        title = title[:89].rsplit(" ", 1)[0] + "…"
    return title + " #Shorts", (caption + "\n\n🤖 AI-assisted story")[:4500]


def find_channel():
    for org in ask("query { account { organizations { id } } }")["account"]["organizations"]:
        for c in ask("query($o: OrganizationId!) { channels(input: {organizationId: $o}) { id name displayName service isQueuePaused } }", o=org["id"])["channels"]:
            if c["service"] == "youtube":
                return org["id"], c
    return None, None


def main():
    if not KEY:
        result("ℹ️ YouTube is not connected yet (no BUFFER_API_KEY), so it was skipped.")
    org, ch = find_channel()
    if not ch:
        result("⚠️ YouTube skipped: no YouTube channel is connected in Buffer.", 1)
    name = ch.get("displayName") or ch.get("name")
    if "--check" in sys.argv:
        result(f"✅ Buffer key works. YouTube channel found: {name}. Nothing was uploaded.")
    title, text = words(json.loads(os.environ.get("PAYLOAD") or "{}"))
    with open(VIDEO, "rb") as f:
        data = f.read()
    b64 = lambda s: base64.b64encode(s.encode()).decode(); asset = None
    for n in range(3):                                      # an upload is not a post: safe to repeat
        try:
            asset = http(UPLOAD, data, {"Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream", "Upload-Length": str(len(data)),
                                        "Upload-Metadata": f"filename {b64('reel.mp4')},organizationId {b64(org)}"})
            wait = 5
            while asset.get("status") == "processing" and wait < 400:
                time.sleep(min(wait, 60)); wait *= 2
                e = ask("query($o: OrganizationId!) { assets(input: {organizationId: $o, ids: [%s]}) { edges { node { id status } } } }" % json.dumps(asset["id"]), o=org)["assets"]["edges"]
                asset = e[0]["node"] if e else asset
            if asset.get("status") in (None, "ready"):
                break
            print("asset:", asset.get("status"))
        except Exception as e:
            print("upload try", n + 1, "failed:", str(e)[:250]); asset = None
        time.sleep(20)
    if not asset or asset.get("status") not in (None, "ready"):
        result("❌ YouTube: Buffer did not accept the video file. Facebook and Instagram are not affected.", 1)
    for n in range(4):                                      # refused = nothing was posted, so asking again is safe
        r = ask("""mutation($i: CreatePostInput!) { createPost(input: $i) { ... on PostActionSuccess { post { id } } ... on MutationError { message } } }""",
                i={"text": text, "channelId": ch["id"], "schedulingType": "automatic", "mode": "shareNow", "aiAssisted": True, "assets": [{"video": {"id": asset["id"]}}],
                   "metadata": {"youtube": {"title": title, "categoryId": CATEGORY, "privacy": "public", "madeForKids": FOR_KIDS, "isAiGenerated": True, "notifySubscribers": True, "type": "short"}}})["createPost"]
        if r.get("post") or not re.search(r"limit|24 hours|too many", r.get("message") or "", re.I): break
        print("daily limit not free yet:", r["message"][:150]); time.sleep(240)              # 2 posts in 24 hours: yesterday's reel may have been a few minutes later than today's
    if not r.get("post"):
        result(f"❌ YouTube: Buffer refused the post: {r.get('message', '?')[:250]}", 1)
    pid = r["post"]["id"]; st = {}
    for _ in range(40):
        time.sleep(15)
        try:
            st = ask("query($i: PostId!) { post(input: {id: $i}) { status externalLink error { message } } }", i=pid)["post"]
        except Exception as e:
            print("status question failed:", str(e)[:150]); continue
        if st.get("status") in ("sent", "error"):
            break
    if st.get("status") == "sent":
        result(f"✅ Posted on YouTube ({name})!\n{st.get('externalLink') or ''}".strip())
    if st.get("status") == "error":
        result(f"❌ YouTube refused the Short: {((st.get('error') or {}).get('message') or '?')[:250]}", 1)
    result("⏳ YouTube: the Short was handed to Buffer but is not confirmed yet. Please look at the channel in a few minutes.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, KeyError, TypeError) as e:
        result(f"❌ YouTube posting failed: {type(e).__name__}: {str(e)[:250]}", 1)
