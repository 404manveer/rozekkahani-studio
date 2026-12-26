"""post_youtube.py against a pretend Buffer."""
import io, json, os, runpy, sys, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def go(tmp_path, monkeypatch, *args, key="k", channel="youtube", status="sent", payload=None):
    (tmp_path / "out").mkdir(); monkeypatch.chdir(tmp_path); (tmp_path / "out/final.mp4").write_bytes(b"x" * 10); log = dict(uploads=0, posts=[])
    def op(req, timeout=0):
        if "uploads" in req.full_url: log["uploads"] += 1; d = {"id": "a1", "status": "processing"}
        else:
            q = json.loads(req.data); t = q["query"]
            if "organizations" in t: r = {"account": {"organizations": [{"id": "o1"}]}}
            elif "channels(" in t: r = {"channels": [{"id": "c1", "name": "Dadi", "displayName": "Dadi ki Kahani", "service": channel}]}
            elif "assets(" in t: r = {"assets": {"edges": [{"node": {"id": "a1", "status": "ready"}}]}}
            elif "createPost" in t: log["posts"].append(q["variables"]["i"]); r = {"createPost": {"post": {"id": "p1"}}}
            else: r = {"post": {"status": status, "externalLink": "https://youtube.com/shorts/x", "error": {"message": "limit"}}}
            d = {"data": r}
        return io.BytesIO(json.dumps(d).encode())
    monkeypatch.setattr(urllib.request, "urlopen", op); monkeypatch.setattr("time.sleep", lambda s: None); monkeypatch.setenv("BUFFER_API_KEY", key)
    monkeypatch.setenv("PAYLOAD", json.dumps(payload or {"title": "दादी <की> कहानी", "caption": "कैप्शन #DadiKiKahani"})); monkeypatch.setattr(sys, "argv", ["x", *args]); code = 0
    try: runpy.run_path(os.path.join(ROOT, "scripts", "post_youtube.py"), run_name="__main__")
    except SystemExit as e: code = e.code or 0
    return code, log, open("out/yt_result.txt", encoding="utf-8").read()
def test_morning(tmp_path, monkeypatch):
    c, l, r = go(tmp_path, monkeypatch, "morning"); y = l["posts"][0]["metadata"]["youtube"]
    assert c == 0 and "shorts/x" in r and y["madeForKids"] is True and y["isAiGenerated"] is True and y["privacy"] == "public" and "<" not in y["title"] and l["posts"][0]["mode"] == "shareNow"
def test_evening_is_not_for_kids(tmp_path, monkeypatch): assert go(tmp_path, monkeypatch, "evening")[1]["posts"][0]["metadata"]["youtube"]["madeForKids"] is False
def test_no_key_is_quiet(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "morning", key=""); assert c == 0 and r.startswith("ℹ️") and not l["uploads"]
def test_check_uploads_nothing(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", "--check"); assert c == 0 and "Dadi ki Kahani" in r and not l["uploads"] and not l["posts"]
def test_no_channel(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", channel="tiktok"); assert c == 1 and not l["posts"]
def test_refused_is_not_posted_twice(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", status="error"); assert c == 1 and len(l["posts"]) == 1 and "limit" in r
def test_long_title(tmp_path, monkeypatch): t = go(tmp_path, monkeypatch, "morning", payload={"title": "कहानी " * 40})[1]["posts"][0]["metadata"]["youtube"]["title"]; assert len(t) <= 100
