"""post_instagram.py against a pretend Instagram: retries with new containers, never publishes in test mode."""
import io, json, os, runpy, subprocess, sys, urllib.request, pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def go(tmp_path, monkeypatch, refuse, test=False):
    (tmp_path / "out").mkdir(); monkeypatch.chdir(tmp_path)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=108x192:r=30:d=2", "-f", "lavfi", "-i", "sine=d=2.4", "-pix_fmt", "yuv420p", "out/final.mp4"], check=True)
    log = dict(containers=0, published=0, waits=[])
    def op(req, timeout=0):
        u = req.full_url
        if "rupload" in u: d = {"success": True} if log["containers"] > refuse else {"error": "refused"}
        elif u.endswith("/media"): log["containers"] += 1; log["cover"] = b"thumb_offset=5500" in req.data; d = {"id": f"c{log['containers']}"}
        elif u.endswith("/media_publish"): log["published"] += 1; d = {"id": "m1"}
        elif "status_code" in u: d = {"status_code": "FINISHED"}
        elif "instagram_business_account" in u: d = {"instagram_business_account": {"id": "ig"}}
        elif "permalink" in u: d = {"permalink": "https://www.instagram.com/reel/x/"}
        else: log["fb"] = log.get("fb", 0) + 1; d = {"data": []}
        return io.BytesIO(json.dumps(d).encode())
    monkeypatch.setattr(urllib.request, "urlopen", op); monkeypatch.setattr("time.sleep", lambda s: log["waits"].append(s))
    monkeypatch.setenv("FB_PAGE_ID", "1"); monkeypatch.setenv("FB_PAGE_TOKEN", "t"); monkeypatch.setenv("PAYLOAD", '{"caption":"x"}')
    monkeypatch.setattr(sys, "argv", ["post_instagram.py"] + (["--test"] if test else [])); code = 0
    try: runpy.run_path(os.path.join(ROOT, "scripts", "post_instagram.py"), run_name="__main__")
    except SystemExit as e: code = e.code or 0
    return code, log, open("out/ig_result.txt", encoding="utf-8").read()
def test_first_try(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, 0); assert c == 0 and l["published"] == 1 and l["containers"] == 1 and "reel/x" in r
def test_refused_twice_then_accepted(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, 2); assert c == 0 and l["published"] == 1 and l["containers"] == 3 and 60 in l["waits"]
def test_always_refused(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, 99); assert c == 1 and l["published"] == 0 and r.startswith("\u274c")
def test_test_mode_never_publishes(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, 1, True); assert c == 0 and l["published"] == 0 and l["containers"] == 6 and "REFUSED" in r and "accepted" in r
def test_sound_never_longer_than_picture(tmp_path, monkeypatch):
    go(tmp_path, monkeypatch, 0); d = [float(x) for x in subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=duration", "-of", "csv=p=0", "out/ig_720p.mp4"], text=True).split()]; assert d[1] < d[0]
def test_manual_post_never_uses_the_newest_facebook_reel(tmp_path, monkeypatch): monkeypatch.setenv("NO_FB_LINK", "1"); c, l, r = go(tmp_path, monkeypatch, 99); assert c == 1 and l["published"] == 0 and not l.get("fb")
def test_daily_post_still_tries_the_facebook_link(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, 99); assert l.get("fb")
def test_evening_cover_is_sent(tmp_path, monkeypatch): monkeypatch.setenv("COVER_MS", "5500"); c, l, r = go(tmp_path, monkeypatch, 0); assert c == 0 and l["cover"]
def test_no_cover_for_morning(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, 0); assert c == 0 and not l["cover"]
