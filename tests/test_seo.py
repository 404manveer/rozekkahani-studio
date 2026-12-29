"""The SEO engine: honest titles, right lengths, readable covers, and a reel that is posted even when all of this fails."""
import copy, io, json, os, runpy, subprocess, sys, urllib.error, urllib.parse, urllib.request
import pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, os.path.join(ROOT, "scripts")]
from seo import make, words as W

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


def test_morning_story():
    st = W.from_morning(MORNING); p = W.build(st); assert W.check(p) == [] and "Part" not in p["youtube"]["title"] and "मुन्नी" in p["youtube"]["title"] and "आँगन" not in json.dumps(p, ensure_ascii=False)
    assert W.build(st, {"group": "horror"})["group"] != "horror" and W.build(st, {"group": "emotional"})["group"] == "emotional"
    for d, g in ((28, "moral"), (29, "mystery"), (27, "inspiring")):
        import datetime; assert W.from_morning(MORNING, datetime.datetime(2026, 12, d))["group"] == g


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


def test_no_letters_when_hindi_cannot_be_joined(monkeypatch, tmp_path):
    from seo import cover as C; film(tmp_path / "f.mp4", "test"); monkeypatch.setattr(C, "can_write", lambda: False); assert C.make(str(tmp_path / "f.mp4"), str(tmp_path / "c.jpg"), "दीया", "morning")["text"] == ""


# ---------- posting ----------
PIC = b"\xff\xd8\xff" + b"x" * 9000 + b"\xff\xd9"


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


def test_youtube_without_a_pack_is_as_before(tmp_path, monkeypatch):
    (tmp_path / "out").mkdir(); monkeypatch.chdir(tmp_path); code, log, said = youtube(tmp_path, monkeypatch); assert code == 0 and log["meta"]["snippet"]["title"] == "old #Shorts" and "tags" not in log["meta"]["snippet"] and "cover" not in log["order"] and "cover" not in said


def test_public_cover_address(tmp_path):
    "the branch reel-covers holds only the picture; the project itself is untouched"
    g = lambda *a, cwd=None: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout
    g("init", "-q", "--bare", str(tmp_path / "hub")); w = tmp_path / "w"; g("init", "-q", str(w)); g("remote", "add", "origin", str(tmp_path / "hub"), cwd=w); (w / "out").mkdir(); (w / "out/cover.jpg").write_bytes(PIC); (w / "secret.txt").write_text("x")
    b = tmp_path / "bin"; b.mkdir(); c = b / "curl"; c.write_text("#!/bin/sh\necho 'content-type: image/jpeg'\n"); c.chmod(0o755); env = {**os.environ, "PATH": f"{b}:{os.environ['PATH']}", "GITHUB_REPOSITORY": "o/r", "SEO_ENGINE": ""}
    run = lambda **e: subprocess.run(["bash", f"{ROOT}/scripts/publish_cover.sh"], cwd=w, env={**env, **e}, capture_output=True, text=True).stdout.strip(); u = run()
    assert u.startswith("https://raw.githubusercontent.com/o/r/") and u.endswith("/cover.jpg") and g("ls-tree", "-r", "--name-only", "reel-covers", cwd=tmp_path / "hub").split() == ["cover.jpg"] and u.split("/")[5] == g("rev-parse", "reel-covers", cwd=tmp_path / "hub").strip()
    assert run(SEO_ENGINE="off") == ""; c.write_text("#!/bin/sh\necho 'HTTP/2 404'\n"); (b / "sleep").write_text("#!/bin/sh\n"); (b / "sleep").chmod(0o755); assert run() == ""
