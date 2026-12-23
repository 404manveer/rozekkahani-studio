"""Post-render QA regression tests on tiny synthetic videos (needs ffmpeg + opencv)."""
import json, os, subprocess, sys, shutil
import pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg missing")
def make_video(tmp, with_text):
    full = os.path.join(ROOT, "assets", "outro", "full.png"); bg = os.path.join(ROOT, "assets", "outro", "bg.png")
    # 4 s of the empty card, then 2 s of the card WITH text (or still empty): the text must "appear"
    a = ["-loop", "1", "-t", "4", "-i", bg]; b = ["-loop", "1", "-t", "2", "-i", full if with_text else bg]
    out = str(tmp / "v.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *a, *b, "-f", "lavfi", "-i", "sine=f=300:d=6", "-filter_complex", "[0:v]scale=1080:1920,fps=30[x];[1:v]scale=1080:1920,fps=30[y];[x][y]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", out], check=True)
    rep = tmp / "r.json"; json.dump(dict(shots=[dict(shot=0, image="/x/a.jpg", span=[0, 3], mode="camera", characters=[]), dict(shot=1, image="/x/assets/outro/bg.png", span=[3, 6], mode="camera", characters=[], outro=True)]), open(rep, "w"))
    (tmp / "work" / "render").mkdir(parents=True); (tmp / "work" / "render" / "index.html").write_text("<html></html>")
    subprocess.run([sys.executable, os.path.join(ROOT, "qa_video.py"), out, str(rep), str(tmp / "work"), "--outdir", str(tmp / "qa")], check=True, capture_output=True)
    return json.load(open(tmp / "qa" / "qa_report.json"))["results"]
def test_closing_text_present_passes(tmp_path):
    r = {x["check"]: x["status"] for x in make_video(tmp_path, True)}
    assert r["closing card shows line 1 (appears after the start)"] == "PASS" and r["closing card shows line 3 (appears after the start)"] == "PASS"
def test_missing_closing_text_fails(tmp_path):                      # the benchmark mistake: only the profile photo
    r = {x["check"]: x["status"] for x in make_video(tmp_path, False)}
    assert r["closing card shows line 1 (appears after the start)"] == "FAIL" and r["closing card shows line 2 (appears after the start)"] == "FAIL"
def test_unverifiable_checks_are_never_reported_as_pass(tmp_path):
    r = {x["check"]: x["status"] for x in make_video(tmp_path, True)}
    assert r["closing narration says the required line"] == "UNVERIFIED" and r["narration spoken matches the script"] == "UNVERIFIED"
def test_sound_effect_files_in_timeline_fail(tmp_path):
    make_video(tmp_path, True); (tmp_path / "work" / "render" / "index.html").write_text('<audio src="assets/whoosh.wav">')
    subprocess.run([sys.executable, os.path.join(ROOT, "qa_video.py"), str(tmp_path / "v.mp4"), str(tmp_path / "r.json"), str(tmp_path / "work"), "--outdir", str(tmp_path / "qa")], check=True, capture_output=True)
    r = {x["check"]: x["status"] for x in json.load(open(tmp_path / "qa" / "qa_report.json"))["results"]}; assert r["no scene-change sound effects in the timeline"] == "FAIL"
