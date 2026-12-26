"""Regression tests. Every confirmed production mistake lives here as a general rule, not as a one-story patch.
Run:  python -m pytest tests -q      (also run by the GitHub Action 'tests')"""
import json, os, sys, copy
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from director import plan as P, validate_plan as VP
FIX = os.path.join(ROOT, "tests", "fixtures")
def plan_of(name): return P.build(open(os.path.join(FIX, name), encoding="utf-8").read())
def msgs(plan): f, w = VP.check(plan); return [m for _, m in f]
def test_good_story_passes_all_gates():
    assert msgs(plan_of("good_story.txt")) == []
def test_narration_concept_must_be_in_picture_prompt():            # footprints narrated, shoe drawn
    m = msgs(plan_of("bad_story.txt")); assert any("footprints" in x for x in m)
def test_missing_item_is_never_drawn_on_a_character():              # "left shoe missing", boy drawn with shoes
    m = msgs(plan_of("bad_story.txt")); assert any("missing" in x for x in m)
def test_objects_are_never_animated_without_story_reason():         # the bouncing shoe
    p = plan_of("good_story.txt"); p["shots"][1]["animation"].append(dict(target="shoe", preset="hop", reason="x")); assert any("no story_reason" in x or "not allowed" in x for x in msgs(p))
def test_forbidden_animation_rejected():
    p = plan_of("good_story.txt"); p["shots"][0]["animation"].append(dict(target="Rohan", preset="object_bounce", reason="x")); m = msgs(p); assert any("not in the capability registry" in x or "forbidden" in x for x in m)
def test_sleeping_character_only_breathes():                        # sleeping puppy must not wag/hop
    p = plan_of("good_story.txt"); s = next(s for s in p["shots"] if any(c["emotion"] == "asleep" for c in s["characters"]))
    assert [a["preset"] for a in s["animation"] if a["target"] == "Chhotu"] == ["sleep_breath"]
    s["animation"].append(dict(target="Chhotu", preset="tail_wag", reason="x")); assert any("asleep" in x for x in msgs(p))
def test_happy_puppy_gets_blink_and_tail_wag():                     # puppy must blink and wag
    p = plan_of("good_story.txt"); s = next(s for s in p["shots"] if any(c["emotion"] == "awake_happy" and c["kind"] == "animal" for c in s["characters"]))
    ps = [a["preset"] for a in s["animation"] if a["target"] == "Chhotu"]; assert "blink" in ps and "tail_wag" in ps
def test_no_sound_effects_on_shots():                               # unwanted whoosh
    p = plan_of("good_story.txt"); p["shots"][2]["sfx"] = ["whoosh"]; assert any("sound effects" in x for x in msgs(p))
def test_no_repeated_transition_and_bloom_limit():
    p = plan_of("good_story.txt"); trs = [s["transition"] for s in p["shots"][:-1]]; assert all(a != b for a, b in zip(trs, trs[1:])) and trs.count("bloom") <= 2
    p["shots"][1]["transition"] = p["shots"][0]["transition"]; assert any("twice in a row" in x for x in msgs(p))
def test_transition_without_engine_support_rejected():
    p = plan_of("good_story.txt"); p["shots"][0]["transition"] = "fireworks"; assert msgs(p)
def test_closing_card_required_and_complete():                      # the permanent magical-night-outro
    p = plan_of("good_story.txt"); c = p["closing_card"]; assert c["component"] == "magical-night-outro" and c["on_screen_text"] == ["Dadi Ki Kahani"] and c["subtitles"] is False
    q = plan_of("good_story.txt"); q["closing_card"]["on_screen_text"] = ["Dadi Ki Kahani", "Like and Follow"]; assert any("closing card" in x for x in msgs(q))
    q = plan_of("good_story.txt"); q["closing_card"]["subtitles"] = True; assert any("closing card" in x for x in msgs(q))
    q = plan_of("good_story.txt"); q["closing_card"]["narration"] = "फॉलो करें"; assert any("closing card" in x for x in msgs(q))
    q = plan_of("good_story.txt"); q["closing_card"]["component"] = "old-card"; assert any("closing card" in x for x in msgs(q))
def test_character_identity_copied_word_for_word():                 # footwear/clothing/appearance drift
    p = plan_of("good_story.txt"); s = next(s for s in p["shots"] if s["characters"]); s["gemini_prompt"] = s["gemini_prompt"].replace("10-year-old Indian boy", "a boy"); assert any("identity" in x for x in msgs(p))
def test_object_count_extraction():
    assert P.count_in("a single brown shoe standing alone", ["shoe"]) == 1 and P.count_in("two shoes", ["shoes", "shoe"]) == 2 and P.count_in("a shoe", ["shoe"]) is None
def test_acceptance_criteria_generated_for_vision_checks():
    p = plan_of("good_story.txt"); s = p["shots"][1]; ids = [a["id"] for a in s["acceptance"]]; assert "S2-missing_item" in ids and "S2-count-shoe" in ids
    assert any(a["critical"] for a in s["acceptance"])
def test_vision_validator_unverified_when_gemini_unavailable(tmp_path):   # never claim PASS without evidence
    from director import validate_images as V
    p = plan_of("good_story.txt"); [open(tmp_path / f'scene_{s["shot_id"]:02d}.jpg', "wb").write(b"x") for s in p["shots"]]
    V.ask = lambda path, q: (None, "HTTP 503"); r = V.validate(p, str(tmp_path)); assert {x["status"] for x in r} == {"UNVERIFIED"}
def test_vision_validator_fails_and_builds_a_correction(tmp_path):
    from director import validate_images as V
    p = plan_of("good_story.txt"); [open(tmp_path / f'scene_{s["shot_id"]:02d}.jpg', "wb").write(b"x") for s in p["shots"]]
    def fake(path, q):
        ids = [l.split('"')[1] for l in q.splitlines() if l.startswith("- id")]
        return {"checks": [{"id": i, "pass": False if "count-shoe" in i else True} for i in ids], "text_in_picture": False, "extra_characters": False, "summary": "x"}, "fake"
    V.ask = fake; r = V.validate(p, str(tmp_path)); bad = [x for x in r if x["status"] == "FAIL"]; assert bad
    assert "MUST FIX" in V.corrected_prompt(p["shots"][bad[0]["shot"] - 1], bad[0]["items"])
def test_shot_sizes_vary():
    p = plan_of("good_story.txt"); sizes = [s["camera"]["size"] for s in p["shots"]]; assert all(not (a == b and a in ("wide", "medium")) for a, b in zip(sizes, sizes[1:]))
