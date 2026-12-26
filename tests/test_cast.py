"""The casting rule of the owner: reuse if it fits, change only clothes or age if it almost fits, otherwise a new character that is kept."""
import json, os, shutil, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import pytest
from PIL import Image, ImageDraw
from assetlib import cast as C, draw, registry as R
S = json.load(open(os.path.join(ROOT, "library", "starter.json"), encoding="utf-8")); STYLE = S["style"]
BOY, GIRL, MAN, WOMAN, OLDM, OLDW, DOG, CAT = S["characters"]; N = C.need_of
have = lambda d: N(d)
def test_same_kind_fits(): assert C.fit(have(BOY), N("9-year-old Indian boy with short hair, wearing a blue shirt and shorts.")) == {}
def test_clothes_in_the_narration_must_be_right(): assert C.fit(have(BOY), N("9-year-old Indian boy with short hair, wearing a blue kurta."), "उसका नीला कुर्ता फट गया") == {"clothes": "a blue kurta"}
def test_uniform_is_a_change_of_clothes(): assert "clothes" in C.fit(have(MAN), N("40-year-old Indian man with a moustache, wearing a khaki postman uniform."))
def test_glasses_can_be_added(): assert "clothes" in C.fit(have(WOMAN), N("45-year-old Indian woman with black hair, wearing a yellow saree, wearing round glasses."))
def test_age_change(): assert C.fit(have(BOY), N("14-year-old Indian boy, wearing a blue shirt.")) == {"age": "14-year-old"}
@pytest.mark.parametrize("asset,want", [(BOY, "8-year-old Indian girl, wearing a frock."), (BOY, "40-year-old Indian man, wearing a kurta."), (WOMAN, "30-year-old Indian man, wearing a kurta."), (MAN, "35-year-old bald Indian man with a beard, wearing a kurta."),
    (DOG, "A white cat with blue eyes."), (DOG, "A small white puppy with pink ears."), (CAT, "A clever green parrot with a red beak."), (BOY, "10-year-old Indian boy with curly hair, wearing a shirt.")])
def test_does_not_fit(asset, want): assert C.fit(have(asset), N(want)) is None
def test_boy_with_a_dog_is_a_boy(): assert N("10-year-old Indian boy who loves his dog, wearing a shirt.")["category"] == "boy"
@pytest.fixture
def world(tmp_path, monkeypatch):
    root = tmp_path / "r"; (root / "library").mkdir(parents=True); shutil.copytree(os.path.join(ROOT, "library", "schemas"), root / "library" / "schemas"); shutil.copy(os.path.join(ROOT, "library", "starter.json"), root / "library"); shutil.copy(os.path.join(ROOT, "library", "registry.json"), root / "library")
    log = dict(n=0, base=[], verdict="PASS")
    def picture(prompt, dst, base=None): log["n"] += 1; log["base"].append(base); im = Image.new("RGB", (300, 400), "white"); ImageDraw.Draw(im).rectangle((50, 50, 200, 100 + 9 * log["n"]), fill=(log["n"] * 20 % 255, 90, 40)); im.save(dst, "JPEG"); return True
    monkeypatch.setattr(draw, "picture", picture); monkeypatch.setattr(draw, "check", lambda p, d, b=None: [dict(name=k, result=log["verdict"], evidence="t") for k in R.MANDATORY_CHECKS]); monkeypatch.chdir(tmp_path)
    C.starter(str(root)); return str(root), log
def play(world, tmp_path, story="test/lost_letter.txt"):
    reg = R.load(os.path.join(world[0], "library", "registry.json")); return C.prepare(os.path.join(ROOT, story), str(tmp_path / "out"), reg, world[0]), (tmp_path / "out" / "story_cast.txt").read_text(encoding="utf-8"), reg
def test_starter_fills_the_old_entries(world):
    reg = R.load(os.path.join(world[0], "library", "registry.json")); assert len(reg["assets"]) == 8 and all(a["status"] == "approved" for a in reg["assets"]) and {"BOY_BASE_001", "DOG_BASE_001"} <= {a["id"] for a in reg["assets"]}; n = world[1]["n"]; C.starter(world[0]); assert world[1]["n"] == n
def test_reuse_change_and_new_in_one_story(world, tmp_path):
    cast, story, reg = play(world, tmp_path); assert [c["action"] for c in cast] == ["reused", "changed", "new"] and len(reg["assets"]) == 10
    assert "green striped" not in story and story.count("bright red t-shirt") == 5 and "white kurta and brown trousers" not in story and "khaki postman uniform" in story and all((tmp_path / "out" / f"ref_{i}.jpg").exists() for i in range(3))
    v = next(a for a in reg["assets"] if a["id"] == cast[1]["asset"]); assert v["role"] == "variant" and v["parent_id"] == "MAN_BASE_001"
def test_second_story_draws_nobody_new(world, tmp_path):
    play(world, tmp_path); n = world[1]["n"]; cast, _, _ = play(world, tmp_path); assert [c["action"] for c in cast] == ["reused"] * 3 and world[1]["n"] == n
def test_busy_gemini_keeps_the_picture_waiting_and_checks_it_later(world, tmp_path):
    world[1]["verdict"] = "UNVERIFIED"; cast, _, reg = play(world, tmp_path); assert cast[2]["action"] == "new" and cast[2]["asset"] is None and (tmp_path / "out" / "ref_2.jpg").exists()
    w = [a for a in reg["assets"] if a["status"] == "candidate"]; assert len(w) == 2 and C.choose(reg, N("A clever green parrot with a red beak."), STYLE) == (None, None)      # waiting pictures are never used
    n = world[1]["n"]; world[1]["verdict"] = "PASS"; C.recheck(reg, world[0]); assert all(a["status"] == "approved" for a in reg["assets"]) and world[1]["n"] == n and C.choose(reg, N("A clever green parrot with a red beak."), STYLE)[0]
def test_waiting_picture_that_fails_is_deleted(world, tmp_path):
    world[1]["verdict"] = "UNVERIFIED"; _, _, reg = play(world, tmp_path); world[1]["verdict"] = "FAIL"; C.recheck(reg, world[0]); assert len(reg["assets"]) == 8 and not os.path.exists(os.path.join(world[0], "library/assets/PARROT_BASE_001"))
def test_failed_picture_is_not_kept(world, tmp_path): world[1]["verdict"] = "FAIL"; cast, _, reg = play(world, tmp_path); assert len(reg["assets"]) == 8 and cast[2]["asset"] is None
def test_plan_still_passes_with_the_chosen_cast(world, tmp_path):
    from director import plan, validate_plan; _, story, _ = play(world, tmp_path); p = plan.build(story); assert [len(s["characters"]) for s in p["shots"]] == [1, 2, 1, 0, 1, 1, 1, 1]
