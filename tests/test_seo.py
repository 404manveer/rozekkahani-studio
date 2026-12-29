"""The SEO engine: honest titles, right lengths, readable covers, and a reel that is posted even when all of this fails."""
import copy, io, json, os, runpy, subprocess, sys, urllib.error, urllib.parse, urllib.request
import pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, os.path.join(ROOT, "scripts")]
from seo import make, words as W
PARTS = [json.load(open(f"{ROOT}/mystery/bank/haveli_{n}.json", encoding="utf-8")) for n in (1, 2, 3, 4)]
MORNING = """IDEA: a girl shares her lamp
TITLE: मुन्नी का दीया
HOOK: दिवाली की रात मुन्नी के घर अंधेरा क्यों था?

SHOT 1
Narration: मुन्नी के पास सिर्फ़ एक दीया बचा था।
SHOT 2
Narration: तभी बाहर बूढ़ी अम्मा के घर से रोने की आवाज़ आई।
SHOT 3
Narration: मुन्नी ने अपना आख़िरी दीया उठाया और चल पड़ी।
SHOT 4
Narration: रास्ते में तेज़ हवा चलने लगी।
SHOT 5
Narration: पूरे गाँव ने अपने दीये मुन्नी के आँगन में रख दिए।
ENDING: बाँटने से रोशनी बढ़ती है। कल फिर मिलेंगे।
CAPTION: एक दीया, एक दोस्ती! 🪔
#DadiKiKahani #HindiKahani"""
GOOD = {"titles": ["हवेली में दीया किसने जलाया?", "ख़ाली हवेली, फिर भी दीया जलता रहा"], "covers": ["अंदर मत जाओ", "दीया किसका था?"], "about": "एक पुरानी ख़ाली हवेली में रात को दीया जलता है। रघु अंदर जाकर देखता है।",
        "question": "आप उस हवेली में अंदर जाते?", "group": "horror", "search": ["हवेली की कहानी", "purani haveli ki kahani"]}


@pytest.mark.parametrize("st", PARTS)
def test_every_posted_part_gets_a_valid_pack_without_ai(st):
    p = W.build(W.from_evening(st)); assert W.check(p) == []; y = p["youtube"]
    assert W.units(y["title"]) <= 100 and f"Part {st['series']['part']}/4" in y["title"] and "Hindi" in y["title"] and "हवेली की भूतनी" in y["title"]
    assert "#DadiKiKahani" in y["description"] and "RozEkKahani" not in json.dumps(p) and len(p["instagram"]["caption"].split("#")) - 1 <= 5 and "AI-assisted" in p["facebook"]["caption"]
    assert not y["title"].startswith(st["title"])                                   # not just the bare name any more


def test_ai_ideas_are_used_when_they_are_good():
    p = W.build(W.from_evening(PARTS[1]), GOOD); assert p["by"] == "AI idea" and p["hook"] in GOOD["titles"] and p["cover_text"] in GOOD["covers"] and W.check(p) == []
    assert "purani haveli ki kahani" in p["youtube"]["tags"] and GOOD["about"] in p["instagram"]["caption"]


@pytest.mark.parametrize("bad,why", [("तारा की शक्ल गुड़िया जैसी थी", "gives away"), ("सच्ची घटना: ख़ाली हवेली का दीया", "not true"), ("हवेली का दीया, लाइक करो", "bait"), ("The Haunted Haveli दीया", "English"), ("समुद्र में डूबा जहाज़ किसका था?", "not about"),
                                     ("हवेली में ख़ूनी दीया", "harsh"), ("रोज़ एक कहानी: हवेली का दीया", "old name"), ("हवेली का दीया!!!", "shouting"), ("", "empty"), ("दीया #haveli", "hashtag")])
def test_bad_ideas_are_refused(bad, why):
    st = W.from_evening(PARTS[1]); assert any(why in x for x in W.problems(bad, st)), W.problems(bad, st)
    p = W.build(st, {"titles": [bad], "covers": [bad]}); assert p["hook"] != bad and p["cover_text"] != bad and W.check(p) == []


def test_reveals_of_later_parts_are_never_in_the_pack():
    for st in PARTS[:3]:
        ai = {"titles": ["मुखिया ने हवेली में दीया जलाया"], "about": "मुखिया ने अपना जुर्म छिपाने के लिए हवेली की अफ़वाह फैलाई।", "search": ["मुखिया का जुर्म"], "question": "क्या मुखिया का जुर्म पकड़ा गया?"}
        assert "जुर्म" not in json.dumps(W.build(W.from_evening(st), ai), ensure_ascii=False)


@pytest.mark.parametrize("ai", [None, [], "x", {}, {"titles": None}, {"titles": [None, 5, {"a": 1}]}, {"titles": "हवेली", "search": 3, "about": ["x"], "question": {}, "group": "zzz", "covers": [[]]}, {"titles": ["ह" * 5000], "search": ["क" * 900] * 50, "about": "<b>हवेली</b> " * 200}])
def test_nonsense_from_the_ai_changes_nothing(ai):
    for st in [W.from_evening(PARTS[1]), W.from_morning(MORNING)]: assert W.check(W.build(st, ai)) == []


def test_morning_story():
    st = W.from_morning(MORNING); p = W.build(st); assert W.check(p) == [] and "Part" not in p["youtube"]["title"] and "मुन्नी" in p["youtube"]["title"] and "आँगन" not in json.dumps(p, ensure_ascii=False)
    assert W.build(st, {"group": "horror"})["group"] != "horror" and W.build(st, {"group": "emotional"})["group"] == "emotional"
    for d, g in ((28, "moral"), (29, "mystery"), (27, "inspiring")):
        import datetime; assert W.from_morning(MORNING, datetime.datetime(2026, 12, d))["group"] == g


def test_complete_story_never_says_part():
    st = copy.deepcopy(PARTS[1]); st["series"] = dict(id="x", part=1, of=1, parts=[]); st["caption"] = "ख़ाली हवेली में दीया! Part 2/4"
    p = W.build(W.from_evening(st)); assert "Part" not in json.dumps({k: p[k] for k in ("youtube", "instagram", "facebook")}) and W.check(p) == []


def test_very_long_names_still_fit():
    st = copy.deepcopy(PARTS[1]); st["title"] = "बहुत पुराने जंगल के बीच खड़ी टूटी हवेली की आख़िरी जलती हुई लालटेन का राज"; st["series_title"] = st["title"]
    p = W.build(W.from_evening(st)); assert W.units(p["youtube"]["title"]) <= 100 and "Part 2/4" in p["youtube"]["title"] and W.check(p) == []


def test_tags_are_counted_like_youtube_does():
    t = W.tag_line(["a b"] * 3 + [f"kahani {i:03}" for i in range(80)], 480); used = sum(len(x) + 2 for x in t) + len(t) - 1; assert 440 < used <= 480 and t[0] == "a b" and t.count("a b") == 1


def test_no_ai_key_and_broken_ai(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False); assert W.ask("x") is None
    monkeypatch.setenv("GEMINI_API_KEY", "SECRET"); n = []
    def broken(req, timeout=0): n.append(timeout); raise urllib.error.HTTPError("u", 503, "busy", {}, None)
    assert W.ask("x", opener=broken) is None and len(n) == len(W.MODELS)
    t = iter([0, 0, 140, 149, 160, 170]); n.clear(); assert W.ask("x", opener=broken, clock=lambda: next(t)) is None and n == [60, 10]          # out of time: stop asking


def film(path, color="gray", seconds=20):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s=1080x1920:r=10:d={seconds}" if color == "test" else f"color={color}:s=1080x1920:r=10:d={seconds}", "-pix_fmt", "yuv420p", str(path)], check=True)


def test_whole_pack_and_silent_log(tmp_path, capsys):
    v = tmp_path / "f.mp4"; film(v, "test"); s = tmp_path / "story.json"; s.write_text(json.dumps(PARTS[1], ensure_ascii=False), encoding="utf-8")
    p = make.run("evening", str(s), str(v), str(tmp_path), "", ask=lambda _: GOOD); from PIL import Image
    im = Image.open(tmp_path / "cover.jpg"); assert im.size == (1080, 1920) and im.format == "JPEG" and p["cover"]["time"] < 14 and (tmp_path / "seo_preview.txt").read_text(encoding="utf-8").startswith("🔎")
    log = capsys.readouterr().out; assert "हवेली" not in log and p["hook"] not in log and "[seo] ready" in log                               # the log of a public repo


def test_a_broken_film_still_gives_the_words(tmp_path):
    (tmp_path / "f.mp4").write_bytes(b"no film"); s = tmp_path / "s.txt"; s.write_text(MORNING, encoding="utf-8")
    def dead(_): raise TimeoutError()
    make.run("morning", str(s), str(tmp_path / "f.mp4"), str(tmp_path), ask=dead); assert (tmp_path / "seo.json").exists() and not (tmp_path / "cover.jpg").exists()


def test_the_command_never_fails(tmp_path):
    r = subprocess.run([sys.executable, "-m", "seo.make", "evening", "nothing.json", "nothing.mp4", str(tmp_path)], cwd=ROOT, capture_output=True, text=True); assert r.returncode == 0 and "old way" in r.stdout


@pytest.mark.parametrize("text", ["बीस साल पुराना दीया", "भूतनी", "वो कौन था?", "अँधेरे में ठंडा हाथ", "मुन्नी का दीया"])
def test_words_stay_inside_the_safe_area(text):
    from seo import cover as C; from PIL import Image
    for badge in ("", "भाग 2"):
        for big in (270, 200):
            rows, sizes, tall = C.measure(text, badge, big)
            for y in (C.SAFE[1] + 20, C.SAFE[3] - tall):
                _, boxes = C.write(Image.new("RGB", (C.W, C.H), (90, 90, 90)), rows, sizes, tall, y, C.LOOK["evening"], badge)
                for x0, y0, x1, y1 in boxes: assert x0 >= 60 and x1 <= 1020 and y0 >= 240 and y1 <= 1680, (text, x0, y0, x1, y1)
                assert min(sizes) >= 100


def face(d, x, y, r=60):
    for dx in (-34, 34):
        d.ellipse((x + dx - 30, y - 30, x + dx + 30, y + 30), fill=(245, 245, 250), outline=(10, 10, 20), width=6); d.ellipse((x + dx - 10, y - 10, x + dx + 10, y + 10), fill=(5, 5, 10))


def test_faces_are_found_and_never_covered():
    pytest.importorskip("cv2"); from seo import cover as C; from PIL import Image, ImageDraw
    for spots in ([(300, 500)], [(760, 1200)], [(300, 1050), (770, 670)], [(540, 960)], []):
        im = Image.new("RGB", (1080, 1920), (70, 50, 80)); d = ImageDraw.Draw(im); [face(d, *s) for s in spots]; fs = C.faces(im); assert len(fs) == len(spots)
        talls = [C.measure("तारा का साया", "भाग 3", b)[2] for b in (270, 200)]; _, (x0, y0, x1, y1), y, k = C.layout(im, fs, talls, True, False); z = 1080 / (x1 - x0)
        assert abs((x1 - x0) / (y1 - y0) - 1080 / 1920) < .01 and x0 >= 0 and y0 >= 0 and x1 <= 1080 and y1 <= 1920
        for fx, fy in spots: a, b = (fy - y0) * z - 34 * z, (fy - y0) * z + 34 * z; assert b <= y or a >= y + talls[k], (spots, y, k)       # the eyes are free


def test_no_scare_no_spoiler_no_closeup_on_the_cover():
    from seo import cover as C; st = PARTS[1]; tl = [dict(n=i, t0=4 * i - 4, t1=4 * i) for i in range(1, 17)]; m = C.moments(st, tl, 60); assert m and max(t for t, _, _ in m) < 4 * 11
    st = copy.deepcopy(st); st["shots"][1]["scene"]["scare"] = True; assert not any(4 < t < 8 for t, _, _ in C.moments(st, tl, 60))


def test_no_letters_when_hindi_cannot_be_joined(monkeypatch, tmp_path):
    from seo import cover as C; film(tmp_path / "f.mp4", "test"); monkeypatch.setattr(C, "can_write", lambda: False); assert C.make(str(tmp_path / "f.mp4"), str(tmp_path / "c.jpg"), "दीया", "morning")["text"] == ""


# ---------- posting ----------
PIC = b"\xff\xd8\xff" + b"x" * 9000 + b"\xff\xd9"
def put_pack(tmp_path, monkeypatch, pic=True, broken=False):
    (tmp_path / "out").mkdir(exist_ok=True); monkeypatch.chdir(tmp_path); monkeypatch.delenv("SEO_ENGINE", raising=False); p = W.build(W.from_evening(PARTS[1]), GOOD)
    if broken: p["youtube"]["title"] = "x" * 200
    (tmp_path / "out/seo.json").write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
    if pic: (tmp_path / "out/cover.jpg").write_bytes(PIC)
    return p


def test_seo_pack_switch_and_broken_pack(tmp_path, monkeypatch):
    import seo_pack; p = put_pack(tmp_path, monkeypatch); assert seo_pack.load("youtube")["title"] == p["youtube"]["title"] and seo_pack.cover() == PIC
    monkeypatch.setenv("SEO_ENGINE", "off"); assert seo_pack.load("youtube") is None and seo_pack.cover() is None
    put_pack(tmp_path, monkeypatch, broken=True); assert seo_pack.load("youtube") is None; (tmp_path / "out/seo.json").write_text("{"); assert seo_pack.load("facebook") is None
    (tmp_path / "out/cover.jpg").write_bytes(PIC[:5000]); assert seo_pack.cover() is None


class R(io.BytesIO):
    def __init__(s, d, status=200, headers=None): super().__init__(json.dumps(d).encode()); s.status = status; s.headers = headers or {}


def youtube(tmp_path, monkeypatch, cover="ok"):
    (tmp_path / "out/final.mp4").write_bytes(b"0123456789"); log = dict(meta=None, order=[], pic=None); left = [2]
    def op(req, timeout=0):
        u = req.full_url
        if "oauth2" in u: return R({"access_token": "A"})
        if "/channels?" in u: return R({"items": [{"snippet": {"title": "T", "customUrl": "@dadikikahanipotli"}}]})
        if "uploadType=resumable" in u: log["meta"] = json.loads(req.data); return R({}, headers={"Location": "https://up"})
        if u == "https://up": log["order"].append("video"); return R({"id": "VID"}, 201)
        if "/videos?" in u: left[0] -= 1; log["order"].append("ask"); return R({"items": [{"status": {"uploadStatus": "processed", "privacyStatus": "public"}, "processingDetails": {"processingStatus": "processing" if left[0] > 0 else "succeeded"}}]})
        if "thumbnails/set" in u:
            log["order"].append("cover"); assert req.data == PIC and "videoId=VID" in u and req.get_header("Content-type") == "image/jpeg"
            if cover != "ok": raise urllib.error.HTTPError("u", cover, "m", {}, io.BytesIO(b'{"error":{"errors":[{"reason":"forbidden"}]}}'))
            return R({})
        raise AssertionError(u)
    monkeypatch.setattr(urllib.request, "urlopen", op); monkeypatch.setattr("time.sleep", lambda s: None); [monkeypatch.setenv(k, "K") for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")]
    monkeypatch.setenv("YT_LIVE", "true"); monkeypatch.setenv("PAYLOAD", '{"title":"old","caption":"old text"}'); monkeypatch.setattr(sys, "argv", ["x", "evening"])
    try: runpy.run_path(f"{ROOT}/scripts/post_youtube.py", run_name="__main__")
    except SystemExit as e: return e.code or 0, log, (tmp_path / "out/yt_result.txt").read_text(encoding="utf-8")


def test_youtube_gets_words_tags_and_cover(tmp_path, monkeypatch):
    p = put_pack(tmp_path, monkeypatch); code, log, said = youtube(tmp_path, monkeypatch); s = log["meta"]["snippet"]
    assert code == 0 and s["title"] == p["youtube"]["title"] and s["tags"] == p["youtube"]["tags"] and s["description"] == p["youtube"]["description"] and log["order"] == ["video", "ask", "ask", "cover"] and "cover set" in said


@pytest.mark.parametrize("code_", [403, 400, 500])
def test_a_refused_youtube_cover_is_only_a_note(tmp_path, monkeypatch, code_):
    put_pack(tmp_path, monkeypatch); code, log, said = youtube(tmp_path, monkeypatch, code_); assert code == 0 and said.startswith("✅ Posted") and "did not take our cover" in said and log["order"].count("video") == 1 and ("verify" in said) == (code_ == 403)


def test_youtube_without_a_pack_is_as_before(tmp_path, monkeypatch):
    (tmp_path / "out").mkdir(); monkeypatch.chdir(tmp_path); code, log, said = youtube(tmp_path, monkeypatch); assert code == 0 and log["meta"]["snippet"]["title"] == "old #Shorts" and "tags" not in log["meta"]["snippet"] and "cover" not in log["order"] and "cover" not in said


@pytest.mark.parametrize("answer", ["ok", "refuse", "break"])
def test_facebook_words_and_cover(tmp_path, monkeypatch, answer):
    p = put_pack(tmp_path, monkeypatch); (tmp_path / "out/final.mp4").write_bytes(b"v"); log = []
    def op(req, timeout=0):
        u = req.full_url
        if u.endswith("/thumbnails"):
            assert PIC in req.data and b'name="is_preferred"\r\n\r\ntrue' in req.data and "SECRET" not in u; log.append("cover")
            if answer == "break": raise ConnectionResetError()
            if answer == "refuse": raise urllib.error.HTTPError(u, 400, "m", {}, io.BytesIO(b'{"error":"no"}'))
            return R({"success": True})
        if "rupload" in u: return R({"success": True})
        if req.get_method() == "POST":
            q = dict(urllib.parse.parse_qsl(req.data.decode())); log.append(q["upload_phase"])
            if q["upload_phase"] == "finish": assert q["description"] == p["facebook"]["caption"]
            return R({"video_id": "V", "success": True})
        return R({"status": {"video_status": "ready", "publishing_phase": {"status": "complete"}}})
    monkeypatch.setattr(urllib.request, "urlopen", op); monkeypatch.setattr("time.sleep", lambda s: None); monkeypatch.setenv("FB_PAGE_ID", "9"); monkeypatch.setenv("FB_PAGE_TOKEN", "SECRET"); monkeypatch.setenv("PAYLOAD", '{"title":"t","caption":"old"}')
    runpy.run_path(f"{ROOT}/scripts/post_facebook.py", run_name="__main__"); said = (tmp_path / "out/post_result.txt").read_text(encoding="utf-8")
    assert log == ["start", "finish", "cover"] and said.startswith("✅ Posted") and ("Own cover set" in said) == (answer == "ok")


def instagram(tmp_path, monkeypatch, refuse_cover_at="none"):
    p = put_pack(tmp_path, monkeypatch); (tmp_path / "out/final.mp4").write_bytes(b"v"); log = []; last = {}
    def op(req, timeout=0):
        u = req.full_url
        if "rupload" in u: return R({"success": True})
        if req.get_method() == "POST":
            q = dict(urllib.parse.parse_qsl(req.data.decode()))
            if "/media_publish" in u: log.append("publish"); return R({"id": "M"})
            assert q["caption"] == p["instagram"]["caption"]; log.append("cover" if "cover_url" in q else "plain"); last.update(q=q)
            if refuse_cover_at == "container" and "cover_url" in q: raise urllib.error.HTTPError(u, 400, "m", {}, io.BytesIO(b'{"error":"cover"}'))
            return R({"id": "C"})
        if "instagram_business_account" in u: return R({"instagram_business_account": {"id": "7"}})
        if "status_code" in u: return R({"status_code": "ERROR" if refuse_cover_at == "processing" and log[-1] == "cover" else "FINISHED"})
        return R({"permalink": "https://ig/x"})
    monkeypatch.setattr(urllib.request, "urlopen", op); monkeypatch.setattr("time.sleep", lambda s: None); monkeypatch.setattr("shutil.which", lambda n: None); monkeypatch.setattr(sys, "argv", ["x"])
    for k, v in dict(FB_PAGE_ID="9", FB_PAGE_TOKEN="SECRET", PAYLOAD='{"title":"t","caption":"old"}', COVER_URL="https://raw.githubusercontent.com/x/y/z/cover.jpg", COVER_MS="3000").items(): monkeypatch.setenv(k, v)
    runpy.run_path(f"{ROOT}/scripts/post_instagram.py", run_name="__main__"); return log, (tmp_path / "out/ig_result.txt").read_text(encoding="utf-8")


def test_instagram_cover(tmp_path, monkeypatch): log, said = instagram(tmp_path, monkeypatch); assert log == ["cover", "publish"] and "Posted" in said
def test_instagram_refuses_the_cover_at_once(tmp_path, monkeypatch): log, said = instagram(tmp_path, monkeypatch, "container"); assert log == ["cover", "plain", "publish"] and "Posted" in said
def test_instagram_refuses_the_cover_later(tmp_path, monkeypatch): log, said = instagram(tmp_path, monkeypatch, "processing"); assert log == ["cover"] * 3 + ["plain", "publish"] and "Posted" in said


def test_public_cover_address(tmp_path):
    "the branch reel-covers holds only the picture; the project itself is untouched"
    g = lambda *a, cwd=None: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout
    g("init", "-q", "--bare", str(tmp_path / "hub")); w = tmp_path / "w"; g("init", "-q", str(w)); g("remote", "add", "origin", str(tmp_path / "hub"), cwd=w); (w / "out").mkdir(); (w / "out/cover.jpg").write_bytes(PIC); (w / "secret.txt").write_text("x")
    b = tmp_path / "bin"; b.mkdir(); c = b / "curl"; c.write_text("#!/bin/sh\necho 'content-type: image/jpeg'\n"); c.chmod(0o755); env = {**os.environ, "PATH": f"{b}:{os.environ['PATH']}", "GITHUB_REPOSITORY": "o/r", "SEO_ENGINE": ""}
    run = lambda **e: subprocess.run(["bash", f"{ROOT}/scripts/publish_cover.sh"], cwd=w, env={**env, **e}, capture_output=True, text=True).stdout.strip(); u = run()
    assert u.startswith("https://raw.githubusercontent.com/o/r/") and u.endswith("/cover.jpg") and g("ls-tree", "-r", "--name-only", "reel-covers", cwd=tmp_path / "hub").split() == ["cover.jpg"] and u.split("/")[5] == g("rev-parse", "reel-covers", cwd=tmp_path / "hub").strip()
    assert run(SEO_ENGINE="off") == ""; c.write_text("#!/bin/sh\necho 'HTTP/2 404'\n"); (b / "sleep").write_text("#!/bin/sh\n"); (b / "sleep").chmod(0o755); assert run() == ""
