"""Static checks of the magical-night-outro component (files, branding rules, approved closing line)."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OD = os.path.join(ROOT, "components", "magical-night-outro"); sys.path.insert(0, OD)
import validate, magical_night_outro as mno
def test_component_is_valid(): assert validate.check() == []
def test_only_page_name_on_screen():
    assert json.load(open(os.path.join(OD, "config.json"), encoding="utf-8"))["text_on_screen"] == ["Dadi Ki Kahani"]
def test_closing_line_is_the_approved_one():
    assert mno.narration_text() == "लाइक और फ़ॉलो कर लीजिए, कल मिलते हैं, दादी की कहानी में।"
def test_no_whoosh_no_music_in_config():
    a = mno.load_config()["audio"]; assert not a["whoosh"] and not a["music"]
def test_duration_follows_the_narration_and_keeps_a_tail():
    c = mno.load_config(); assert mno.duration_for(3.4, c) == round(c["timing"]["voice_lead"] + 3.4 + c["timing"]["tail"], 3) and c["timing"]["tail"] >= 1.0
def test_html_has_no_text_but_the_name_picture_and_no_audio_effects(tmp_path):
    h = mno.build_html(8.0, str(tmp_path / "i.html")); s = open(h, encoding="utf-8").read(); assert "name.png" in s and "profile.png" in s and "whoosh" not in s.lower() and "<audio" not in s
    body = s.split("<body>")[1].split("<script>")[0]; import re; assert not re.sub(r"<[^>]+>", "", body).strip()      # no text nodes at all
def test_audio_element_is_only_the_narration(tmp_path):
    h = mno.build_html(8.0, str(tmp_path / "i.html"), audio=dict(src="assets/closing.wav", start=1.7, dur=3.4)); assert open(h, encoding="utf-8").read().count("<audio") == 1
def test_blend_mode_has_solid_sky_from_the_first_frame(tmp_path):
    s = open(mno.build_html(8.0, str(tmp_path / "i.html"), blend=True), encoding="utf-8").read(); assert 'tl.fromTo("#mno", {opacity:0}, {opacity:1, duration:0.01' in s
