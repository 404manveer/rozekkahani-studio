"""post_youtube.py against a pretend YouTube."""
import email.message, io, json, os, runpy, sys, urllib.error, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DATA = b"0123456789"
class R(io.BytesIO):
    def __init__(s, d=b"", status=200, headers=None): super().__init__(d if isinstance(d, bytes) else json.dumps(d).encode()); s.status = status; s.headers = headers or {}
def err(code, d=None, headers=None):
    h = email.message.Message(); [h.__setitem__(k, v) for k, v in (headers or {}).items()]
    return urllib.error.HTTPError("u", code, "m", h, io.BytesIO(json.dumps(d or {}).encode()))
def go(tmp_path, monkeypatch, *args, live="true", keys=3, handle="@dadikiKahaniPotli", login=None, plan=("ok",), status=None, payload=None, start=None):
    """plan: what happens to each PUT with data: ok / drop4 (4 bytes arrive, line breaks) / lost (all arrives, the answer is lost) / 503"""
    (tmp_path / "out").mkdir(); monkeypatch.chdir(tmp_path); (tmp_path / "out/final.mp4").write_bytes(DATA); log = dict(sessions=0, meta=None, got=b"", made=0, sent=[]); plan = list(plan)
    def op(req, timeout=0):
        u, m = req.full_url, req.get_method()
        if "oauth2" in u:
            if login: raise err(400, {"error": login})
            return R({"access_token": "SECRET-ACCESS"})
        assert req.get_header("Authorization") == "Bearer SECRET-ACCESS"
        if "/channels?" in u: return R({"items": [{"snippet": {"title": "Dadi ki Kahani Potli", "customUrl": handle}}] if handle else []})
        if "uploadType=resumable" in u:
            if start: raise err(403, {"error": {"code": 403, "message": "no", "errors": [{"reason": start}]}})
            log["sessions"] += 1; log["meta"] = json.loads(req.data); return R(headers={"Location": "https://up/s1"})
        if u == "https://up/s1":
            rng = req.get_header("Content-range") or ""
            if rng.startswith("bytes */"):
                if log["made"]: return R({"id": "VID"})
                raise err(308, headers={"Range": f"bytes=0-{len(log['got']) - 1}"} if log["got"] else {})
            if rng: assert int(rng.split()[1].split("-")[0]) == len(log["got"])
            log["sent"].append(len(req.data)); w = plan.pop(0)
            if w == "503": raise err(503)
            if w == "drop4": log["got"] += req.data[:4]; raise ConnectionResetError()
            log["got"] += req.data; assert log["got"] == DATA; log["made"] += 1
            if w == "lost": raise TimeoutError()
            return R({"id": "VID"}, 201)
        if "/videos?" in u: return R({"items": [{"status": status or {"uploadStatus": "processed", "privacyStatus": log["meta"]["status"]["privacyStatus"]}}]})
        raise AssertionError(u)
    monkeypatch.setattr(urllib.request, "urlopen", op); monkeypatch.setattr("time.sleep", lambda s: None)
    for i, n in enumerate(("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")): monkeypatch.setenv(n, "SECRET-KEY" if i < keys else "")
    monkeypatch.setenv("YT_LIVE", live); monkeypatch.setenv("PAYLOAD", json.dumps(payload or {"title": "दादी <की> कहानी", "caption": "कैप्शन #DadiKiKahani"})); monkeypatch.setattr(sys, "argv", ["x", *args]); code = 0
    try: runpy.run_path(os.path.join(ROOT, "scripts", "post_youtube.py"), run_name="__main__")
    except SystemExit as e: code = e.code or 0
    r = open("out/yt_result.txt", encoding="utf-8").read(); assert "SECRET" not in r
    return code, log, r
def test_morning(tmp_path, monkeypatch, capsys):
    c, l, r = go(tmp_path, monkeypatch, "morning"); s = l["meta"]["status"]
    assert c == 0 and l["made"] == 1 and "shorts/VID" in r and s == {"privacyStatus": "public", "selfDeclaredMadeForKids": True, "containsSyntheticMedia": True} and "<" not in l["meta"]["snippet"]["title"]
    assert "SECRET" not in capsys.readouterr().out
def test_evening_is_not_for_kids(tmp_path, monkeypatch): assert go(tmp_path, monkeypatch, "evening")[1]["meta"]["status"]["selfDeclaredMadeForKids"] is False
def test_no_keys_is_quiet(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "morning", keys=0); assert c == 0 and r.startswith("ℹ️") and not l["sessions"]
def test_one_key_missing_is_said(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "morning", keys=2); assert c == 1 and "YT_REFRESH_TOKEN" in r
def test_switch_off_posts_nothing(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "morning", live=""); assert c == 0 and r.startswith("ℹ️") and not l["sessions"]
def test_private_test_works_while_off(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", "--private", live=""); assert c == 0 and l["made"] == 1
def test_check_uploads_nothing(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", "--check"); assert c == 0 and "Potli" in r and not l["sessions"]
def test_private_test(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", "--private"); assert c == 0 and l["meta"]["status"]["privacyStatus"] == "private" and "only you" in r
def test_other_channel_gets_nothing(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", handle="@manveer"); assert c == 1 and "Wrong YouTube channel" in r and not l["sessions"]
def test_no_channel(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", handle=None); assert c == 1 and not l["sessions"]
def test_expired_login(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", login="invalid_grant"); assert c == 1 and "In production" in r
def test_broken_line_sends_only_the_rest(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", plan=("drop4", "ok")); assert c == 0 and l["sent"] == [10, 6] and l["made"] == 1 and l["sessions"] == 1
def test_lost_answer_never_posts_twice(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", plan=("lost",)); assert c == 0 and l["made"] == 1 and l["sent"] == [10]
def test_busy_server(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", plan=("503", "503", "ok")); assert c == 0 and l["made"] == 1
def test_quota(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", start="quotaExceeded"); assert c == 1 and "daily limit" in r and not l["made"]
def test_rejected(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", status={"uploadStatus": "rejected", "rejectionReason": "duplicate"}); assert c == 1 and "duplicate" in r and l["made"] == 1
def test_private_instead_of_public_is_said(tmp_path, monkeypatch): c, l, r = go(tmp_path, monkeypatch, "evening", status={"uploadStatus": "processed", "privacyStatus": "private"}); assert c == 1 and "not public" in r
def test_part_number_in_title(tmp_path, monkeypatch): assert go(tmp_path, monkeypatch, "evening", payload={"title": "बीस साल पुराना दीया", "caption": "दीया जल रहा था। Part 2/4\n#DadiKiKahani"})[1]["meta"]["snippet"]["title"] == "बीस साल पुराना दीया | Part 2/4 #Shorts"
def test_long_title_keeps_part(tmp_path, monkeypatch): t = go(tmp_path, monkeypatch, "evening", payload={"title": "कहानी " * 40, "caption": "x Part 12/14"})[1]["meta"]["snippet"]["title"]; assert len(t) <= 100 and "Part 12/14" in t
def test_long_words(tmp_path, monkeypatch):
    s = go(tmp_path, monkeypatch, "morning", payload={"title": "कहानी " * 40, "caption": "कहानी " * 900})[1]["meta"]["snippet"]; assert len(s["title"]) <= 100 and len(s["description"].encode()) <= 5000
