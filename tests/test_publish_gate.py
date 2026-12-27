"""What may stop the 7:00 AM post, and V2's box reading."""
import json, os, sys, pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from director.publish_gate import decide
def out(tmp, pics=("PASS",), qa=(), stop="", note=""):
    (tmp / "qa").mkdir(); (tmp / "stop.txt").write_text(stop); (tmp / "note.txt").write_text(note)
    (tmp / "image_check.json").write_text(json.dumps(dict(results=[dict(shot=i + 1, status=s) for i, s in enumerate(pics)])))
    (tmp / "qa" / "qa_report.json").write_text(json.dumps(dict(results=[dict(check=c, status=s, shot=2) for c, s in qa]))); return decide(str(tmp))
def test_good_video_posts(tmp_path): assert out(tmp_path, qa=[("audio track present", "PASS")]) == dict(hold=False, stop=[], note=[])
def test_this_mornings_video_would_have_posted(tmp_path):      # 27 Dec: pictures UNVERIFIED (Gemini busy), one small FAIL, V2 fell back
    g = out(tmp_path, ("PASS", "UNVERIFIED"), [("tail rig", "FAIL"), ("narration spoken matches the script", "UNVERIFIED")], note="V2 did not finish\n"); assert not g["hold"] and len(g["note"]) == 3
def test_wrong_picture_stops(tmp_path): assert out(tmp_path, ("PASS", "FAIL"))["stop"] == ["wrong picture in shot 2"]
@pytest.mark.parametrize("c", ["audio track present", "closing voice is present", "character solid (opaque)", "duration <= 90 s", "only living characters animated"])
def test_broken_video_stops(tmp_path, c): assert out(tmp_path, qa=[(c, "FAIL")])["hold"]
def test_missing_card_or_slideshow_stops(tmp_path): assert out(tmp_path, stop="engine failed, slideshow used\n")["hold"]
def test_unchecked_video_stops(tmp_path): assert decide(str(tmp_path))["hold"]
def tidy():
    s = open(os.path.join(ROOT, "animation-v2/engine/find_boxes.py"), encoding="utf-8").read(); ns = {}; exec(s[s.index("CLOTH = "):s.index("d = None; last = None")], ns); return ns["tidy"]
B = [100, 200, 500, 600]
def test_boxes_as_asked(): assert tidy()(dict(characters=[B], cloths=[dict(name="towel", box=B)], window=None)) == dict(characters=[B], cloths=[dict(name="towel", box=B)], window=None)
def test_boxes_of_small_models():
    r = tidy()([dict(box_2d=B, label="boy"), dict(box_2d=B, label="red curtain"), dict(box_2d=B, label="window")]); assert len(r["characters"]) == 1 and r["cloths"][0]["name"] == "red curtain" and r["window"] == B
    assert tidy()([dict(characters=[dict(box_2d=B)], cloths=[B], window=[B])]) == dict(characters=[B], cloths=[dict(name="cloth0", box=B)], window=B)
def test_nonsense_boxes_are_dropped_or_refused():
    assert tidy()(dict(characters=[[1, 2, 3], "x", [0, 0, 2000, 5]], cloths=None, window=[]))["characters"] == []
    with pytest.raises(ValueError): tidy()([B, B])
def test_qa_pictures_step_never_deletes_the_project():
    for f in ("make-video", "cast-test", "test-engine"): y = open(os.path.join(ROOT, f".github/workflows/{f}.yml"), encoding="utf-8").read(); assert "git rm -rf" not in y and "checkout -q --orphan" not in y
