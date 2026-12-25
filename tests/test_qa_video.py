"""Post-render QA regression tests on small synthetic videos that imitate the magical-night closing card (needs ffmpeg + opencv + pillow)."""
import json, os, subprocess, sys, shutil
import pytest
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OD = os.path.join(ROOT, "components", "magical-night-outro")
pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg missing")
CFG = json.load(open(os.path.join(OD, "config.json"), encoding="utf-8"))
NS, VS = 3.0, CFG["timing"]["voice_lead"]
def card_image(with_name=True, extra_text=False, squeeze=False):
    im = Image.new("RGB", (1080, 1920), (8, 20, 60)); d = CFG["profile"]["diameter"]
    p = Image.open(os.path.join(OD, "profile.png")).convert("RGB"); p = p.resize((d, d if not squeeze else int(d * 0.8))) if squeeze else p.resize((d, d))
    if squeeze: pad = Image.new("RGB", (d, d), (8, 20, 60)); pad.paste(p, (0, int(d * 0.1))); p = pad
    m = Image.new("L", (d, d), 0); ImageDraw.Draw(m).ellipse((0, 0, d - 1, d - 1), fill=255); im.paste(p, ((1080 - d) // 2, CFG["profile"]["center_y"] - d // 2), m)
    if with_name:
        n = Image.open(os.path.join(OD, "name.png")).convert("RGBA"); w = CFG["page_name"]["width"]; n = n.resize((w, int(n.height * w / n.width))); im.paste(n, ((1080 - w) // 2, CFG["page_name"]["top"]), n)
    if extra_text:
        ImageDraw.Draw(im).text((120, 1560), "Like and Follow", font=ImageFont.truetype("/usr/share/fonts/truetype/freefont/FreeSerifBold.ttf", 130), fill=(250, 214, 120))
    return im
def build(tmp, with_name=True, extra_text=False, squeeze=False, whoosh=False, short_tail=False, silent=False, overlap=0.9):
    early = card_image(False, False, squeeze); late = card_image(with_name, extra_text, squeeze); early.save(tmp / "e.png"); late.save(tmp / "l.png")
    card = VS + NS + (0.4 if short_tail else CFG["timing"]["tail"]); tone = "0.25*sin(2*PI*180*t)*(0.6+0.4*sin(2*PI*4*t))"
    expr = f"if(between(t,{VS},{VS + NS}),{tone},0)" if not silent else "0"
    if whoosh: expr = f"if(between(t,1.0,1.4),0.3*sin(2*PI*900*t),{expr})"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-t", "1.3", "-i", str(tmp / "e.png"), "-loop", "1", "-t", f"{card - 1.3:.3f}", "-i", str(tmp / "l.png"), "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={card}",
                    "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0,fps=30,format=yuv420p[v]", "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-c:a", "aac", str(tmp / "outro.mp4")], check=True)
    json.dump(dict(narration_s=NS, card_s=round(card, 3), voice_start=VS), open(tmp / "outro.json", "w"))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x806040:s=1080x1920:d=3:r=30", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(tmp / "story.mp4")], check=True)
    subprocess.run([sys.executable, os.path.join(OD, "append_outro.py"), str(tmp / "story.mp4"), str(tmp / "outro.mp4"), str(tmp / "final.mp4"), "--overlap", str(overlap)], check=True, capture_output=True)
    json.dump(dict(shots=[dict(shot=0, image="/x/a.jpg", span=[0, 3], mode="camera", characters=[])]), open(tmp / "r.json", "w"))
    (tmp / "work" / "render").mkdir(parents=True, exist_ok=True); (tmp / "work" / "render" / "index.html").write_text("<html></html>")
    run_qa(tmp); return {x["check"]: x["status"] for x in json.load(open(tmp / "qa" / "qa_report.json"))["results"]}
def run_qa(tmp):
    env = dict(os.environ, OUTRO_DIR=OD); subprocess.run([sys.executable, os.path.join(ROOT, "qa_video.py"), str(tmp / "final.mp4"), str(tmp / "r.json"), str(tmp / "work"), "--outdir", str(tmp / "qa")], check=True, capture_output=True, env=env)
GOOD = ["smooth change from the story into the closing card", "closing card shows the correct profile picture (undistorted)", "closing card shows the page name below the picture (fades in)", "closing card has no other text (no like/follow line, no subtitles)",
        "closing card background is the dark midnight blue", "closing voice is present", "closing voice starts on time with the card", "closing voice is not cut off", "no whoosh or other sound on the closing card"]
def test_good_closing_card_passes(tmp_path):
    r = build(tmp_path); assert all(r[k] == "PASS" for k in GOOD), {k: r[k] for k in GOOD}
def test_missing_page_name_fails(tmp_path):
    assert build(tmp_path, with_name=False)["closing card shows the page name below the picture (fades in)"] == "FAIL"
def test_extra_promotional_text_fails(tmp_path):                    # "Like and Follow" written on the card, or closing subtitles
    assert build(tmp_path, extra_text=True)["closing card has no other text (no like/follow line, no subtitles)"] == "FAIL"
def test_distorted_profile_picture_fails(tmp_path):
    assert build(tmp_path, squeeze=True)["closing card shows the correct profile picture (undistorted)"] == "FAIL"
def test_whoosh_on_the_card_fails(tmp_path):
    assert build(tmp_path, whoosh=True)["no whoosh or other sound on the closing card"] == "FAIL"
def test_silent_voice_fails(tmp_path):
    assert build(tmp_path, silent=True)["closing voice is present"] == "FAIL"
def test_voice_too_close_to_the_end_fails(tmp_path):                # voice could be cut off
    assert build(tmp_path, short_tail=True)["closing voice is not cut off"] == "FAIL"
def test_unverifiable_checks_are_never_reported_as_pass(tmp_path):
    r = build(tmp_path); assert r["closing narration says the required line"] == "UNVERIFIED" and r["narration spoken matches the script"] == "UNVERIFIED"
def test_card_not_appended_fails(tmp_path):
    build(tmp_path); os.remove(tmp_path / "final.outro.json"); run_qa(tmp_path)
    r = {x["check"]: x["status"] for x in json.load(open(tmp_path / "qa" / "qa_report.json"))["results"]}; assert r["closing card present"] == "FAIL"
def test_sound_effect_files_in_timeline_fail(tmp_path):
    build(tmp_path); (tmp_path / "work" / "render" / "index.html").write_text('<audio src="assets/whoosh.wav">'); run_qa(tmp_path)
    r = {x["check"]: x["status"] for x in json.load(open(tmp_path / "qa" / "qa_report.json"))["results"]}; assert r["no scene-change sound effects in the timeline"] == "FAIL"
def test_hard_cut_into_the_card_fails(tmp_path):
    assert build(tmp_path, overlap=0.04)["smooth change from the story into the closing card"] == "FAIL"
def test_story_words_during_the_crossfade_do_not_count_as_closing_voice(tmp_path):
    r = build(tmp_path); assert r["closing voice starts on time with the card"] == "PASS"
