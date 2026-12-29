"""
Our own YouTube uploader: publishes out/final.mp4 as a Short on the channel "Dadi ki Kahani Potli" with the official YouTube Data API. Free, no other company.
(Since 2 Nov 2026 YouTube no longer locks uploads of small, unaudited API projects as private: developers.google.com/youtube/v3/revision_history)
Needs three GitHub secrets, made once by the owner (see docs/YOUTUBE_SETUP.md): YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN. Without them YouTube is skipped.
On/off switch for public posts: repo variable YT_LIVE = true (anything else, or no variable = off).
usage: post_youtube.py morning|evening [--check | --private]
  --check    only look whether the login works and belongs to the right channel; uploads nothing
  --private  upload as PRIVATE (only the owner can see it): for tests
Never prints a key. Writes a short result to out/yt_result.txt.
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seo_pack

KIND = "evening" if "evening" in sys.argv else "morning"
PRIVACY = "private" if "--private" in sys.argv else "public"
NAMES = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")
KEYS = {n: os.environ.get(n, "").strip() for n in NAMES}
HANDLE = os.environ.get("YT_HANDLE", "").strip().lstrip("@").lower() or "dadikikahanipotli"      # safety: never upload to another channel of the owner
API, UPLOAD, TOKEN = "https://www.googleapis.com/youtube/v3", "https://www.googleapis.com/upload/youtube/v3/videos", "https://oauth2.googleapis.com/token"
VIDEO = "out/final.mp4"
# YouTube asks every creator to declare this truthfully: gentle children's cartoons = yes, the horror serial = no. Change with the repo variable YT_MORNING_FOR_KIDS.
FOR_KIDS = KIND == "morning" and os.environ.get("YT_MORNING_FOR_KIDS", "true").strip().lower() != "false"
CATEGORY = "1" if KIND == "morning" else "24"      # Film & Animation / Entertainment
os.makedirs("out", exist_ok=True)


class Refused(RuntimeError):
    """YouTube answered with an error. .reason is its short machine word."""
    def __init__(self, code, body):
        try:
            e = json.loads(body); e = e.get("error", e) if isinstance(e, dict) else {}
            self.reason = e if isinstance(e, str) else ((e.get("errors") or [{}])[0].get("reason") or e.get("status") or "?")
            said = "" if isinstance(e, str) else e.get("message", "")
        except (ValueError, AttributeError, IndexError):
            self.reason, said = "?", body[:150]
        self.code = code; super().__init__(f"{code} {self.reason}: {re.sub('<[^>]+>', '', said)[:200]}")


def result(text, code=0):
    with open("out/yt_result.txt", "w", encoding="utf-8") as f:
        f.write(text)
    print(text); sys.exit(code)


def http(method, url, body=None, headers=None, timeout=120):
    "-> (status, headers, bytes). 308 (upload not finished) is a normal answer. Raises Refused, or OSError when the connection broke."
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        if e.code == 308:
            return 308, e.headers, b""
        raise Refused(e.code, e.read().decode(errors="replace"))


def patient(fn, tries=4):
    "for harmless questions only: ask again after a broken line or a busy server"
    for n in range(tries):
        try:
            return fn()
        except Refused as e:
            if e.code < 500 or n == tries - 1: raise
        except OSError:
            if n == tries - 1: raise
        time.sleep(5 * 2 ** n)


def login():
    body = urllib.parse.urlencode({"client_id": KEYS[NAMES[0]], "client_secret": KEYS[NAMES[1]], "refresh_token": KEYS[NAMES[2]], "grant_type": "refresh_token"}).encode()
    try:
        d = json.loads(patient(lambda: http("POST", TOKEN, body, {"Content-Type": "application/x-www-form-urlencoded"}))[2])
    except Refused as e:
        if e.reason == "invalid_grant":
            result("❌ YouTube login has expired or was removed. Make a new YT_REFRESH_TOKEN (docs/YOUTUBE_SETUP.md, step 4). If this happens every 7 days, the Google app is still on \"Testing\": set it to \"In production\".", 1)
        if e.reason in ("invalid_client", "unauthorized_client"):
            result("❌ YouTube: YT_CLIENT_ID, YT_CLIENT_SECRET and YT_REFRESH_TOKEN do not belong together. Please save all three again.", 1)
        raise
    return {"Authorization": "Bearer " + d["access_token"]}


def words(payload):
    "title (at most 100 characters) and description for YouTube"
    title = re.sub(r"[<>]", "", re.sub(r"\s+", " ", payload.get("title") or "")).strip() or "Dadi Ki Kahani"
    caption = re.sub(r"[<>]", "", payload.get("caption") or title).strip()
    part = re.search(r"\bPart \d+/\d+", caption)              # a serial: say in the title which part it is
    part = f" | {part.group(0)}" if part and "part" not in title.lower() else ""
    if len(title) + len(part) > 90:
        title = title[:89 - len(part)].rsplit(" ", 1)[0] + "…"
    title += part
    text = caption + "\n\n🤖 AI-assisted story"
    while len(text.encode("utf-8")) > 4900:                  # Hindi letters take 3 bytes each; the limit is 5000
        text = text[:-50]
    return title + " #Shorts", text


def set_cover(auth, vid):
    "our own cover. -> a short note for the owner. The Short is already online, so a refused cover is only a note"
    pic = seo_pack.cover()
    if not pic:
        return ""
    for n in range(3):
        try:
            http("POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}&uploadType=media", pic, {**auth, "Content-Type": "image/jpeg"})
            return "\n🖼️ Own cover set."
        except Refused as e:
            if n < 2 and (e.code >= 500 or e.reason in ("videoNotFound", "rateLimitExceeded")):
                time.sleep(20); continue
            why = " Most likely the channel is not verified yet: do it once at youtube.com/verify with your phone number." if e.code == 403 else ""
            return f"\n⚠️ YouTube did not take our cover ({e.reason}).{why}"
        except OSError:
            time.sleep(20)
    return "\n⚠️ YouTube did not take our cover (no answer)."


def channel(auth):
    "-> (name, handle) of the channel this login belongs to; stops if it is not our channel"
    items = json.loads(patient(lambda: http("GET", f"{API}/channels?part=snippet&mine=true", headers=auth))[2]).get("items") or []
    if not items:
        result("❌ This Google login has no YouTube channel. Sign in again and choose the channel \"Dadi ki Kahani Potli\".", 1)
    s = items[0]["snippet"]; handle = (s.get("customUrl") or "").lstrip("@")
    if handle.lower() != HANDLE:
        result(f"❌ Wrong YouTube channel: the login belongs to \"{s.get('title')}\" (@{handle or '?'}), not to @{HANDLE}. Nothing was uploaded. Sign in again and choose the right channel.", 1)
    return s.get("title"), handle


def upload(auth, meta):
    """Resumable upload: ONE session = at most ONE video. After a broken line we ask how much arrived and send only the rest, so no reel is posted twice."""
    size = os.path.getsize(VIDEO)
    start = lambda: http("POST", f"{UPLOAD}?uploadType=resumable&part=snippet,status,paidProductPlacementDetails", json.dumps(meta).encode(),
                         {**auth, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"})
    session = patient(start)[1]["Location"]                  # opening a session creates no video yet: safe to repeat
    with open(VIDEO, "rb") as f:
        data = f.read()
    done = 0
    for n in range(8):
        try:
            st, _, body = http("PUT", session, data[done:], {**auth, "Content-Type": "video/mp4", **({"Content-Range": f"bytes {done}-{size - 1}/{size}"} if done else {})}, 600)
            if st in (200, 201): return json.loads(body)["id"]
        except Refused as e:
            if e.code < 500: raise
            print("server busy:", e)
        except OSError as e:
            print("line broke:", type(e).__name__)
        time.sleep(min(5 * 2 ** n, 60))
        try:                                                 # how much arrived? (finished uploads answer with the video)
            st, h, body = http("PUT", session, b"", {**auth, "Content-Range": f"bytes */{size}"})
            if st in (200, 201): return json.loads(body)["id"]
            done = int(h["Range"].split("-")[1]) + 1 if h.get("Range") else 0
            print(f"{done} of {size} bytes arrived")
        except Refused as e:
            if e.code < 500: raise
        except OSError:
            pass
    raise RuntimeError("the upload did not finish after 8 tries")


def main():
    if "--check" not in sys.argv and PRIVACY == "public" and os.environ.get("YT_LIVE", "").strip().lower() != "true":
        result("ℹ️ YouTube is switched off (repo variable YT_LIVE is not \"true\"), so it was skipped.")
    missing = [n for n in NAMES if not KEYS[n]]
    if len(missing) == 3:
        result("ℹ️ YouTube is not connected yet, so it was skipped.")
    if missing:
        result("❌ YouTube: this GitHub secret is missing: " + ", ".join(missing), 1)
    auth = login(); name, handle = channel(auth)
    if "--check" in sys.argv:
        result(f"✅ YouTube login works. Channel: {name} (@{handle}). Nothing was uploaded.")
    title, text = words(json.loads(os.environ.get("PAYLOAD") or "{}")); tags = {}
    pack = seo_pack.load("youtube")                          # title, description and tags of our SEO engine; without it as before
    if pack:
        title, text, tags = pack["title"], pack["description"], {"tags": pack["tags"]}
    vid = upload(auth, {"snippet": {"title": title, "description": text, "categoryId": CATEGORY, "defaultLanguage": "hi", "defaultAudioLanguage": "hi", **tags},
                        "status": {"privacyStatus": PRIVACY, "selfDeclaredMadeForKids": FOR_KIDS, "containsSyntheticMedia": True},
                        "paidProductPlacementDetails": {"hasPaidProductPlacement": False}})
    link = f"https://www.youtube.com/shorts/{vid}"; print("uploaded:", link); s, ready = {}, ""
    for _ in range(24):                                      # the video exists now: only look, never upload again
        time.sleep(15)
        try:
            items = json.loads(http("GET", f"{API}/videos?part=status,processingDetails&id={vid}", headers=auth)[2]).get("items") or []
            s = items[0]["status"] if items else s; ready = ((items[0].get("processingDetails") or {}).get("processingStatus") if items else None) or ready
        except (OSError, RuntimeError, ValueError) as e:
            print("status question failed:", str(e)[:150]); continue
        if s.get("uploadStatus") in ("rejected", "failed", "deleted") or s.get("uploadStatus") == "processed" and ready != "processing":
            break                                            # YouTube: a Short takes an own cover only after processing has finished
    up = s.get("uploadStatus")
    if up in ("rejected", "failed", "deleted"):
        result(f"❌ YouTube did not accept the Short ({up}: {s.get('rejectionReason') or s.get('failureReason') or 'no reason given'}).\n{link}", 1)
    note = set_cover(auth, vid)
    if PRIVACY == "private":
        result(f"✅ Private YouTube test uploaded: only you can see it.\n{name}: https://studio.youtube.com/video/{vid}/edit{note}")
    if s.get("privacyStatus") not in (None, "public"):
        result(f"⚠️ The Short is on YouTube but it is {s['privacyStatus']}, not public. Please look in YouTube Studio.\n{link}", 1)
    result(f"✅ Posted on YouTube ({name})!\n{link}" + ("" if up == "processed" else "\n(YouTube is still processing it.)") + note)


if __name__ == "__main__":
    try:
        main()
    except Refused as e:
        hint = {"quotaExceeded": " The free daily limit is used up.", "uploadLimitExceeded": " The channel has reached YouTube's own daily upload limit.", "youtubeSignupRequired": " The Google account has no channel.",
                "insufficientPermissions": " The login lacks a permission: tick both boxes when you allow access.", "accessNotConfigured": " Turn on \"YouTube Data API v3\" in the Google project."}.get(e.reason, "")
        result(f"❌ YouTube refused: {e}.{hint} Facebook and Instagram are not affected.", 1)
    except (RuntimeError, OSError, KeyError, TypeError, ValueError) as e:
        result(f"❌ YouTube posting failed: {type(e).__name__}: {str(e)[:250]}", 1)
