"""Step 4 (29 Dec 2026): openings, the central question, honest plan reasons, spoken style, old plots, pronunciation and the film's first ten seconds."""
import copy
import json
import subprocess
import sys

import pytest

from mystery import studio_episodes as E, studio_flow as flow, studio_opening as O, studio_providers as P, studio_report as report, studio_rules as R
from mystery.tests.studio_fakes import PART, World, draft
from mystery.tests.test_studio_episodes import build, plan, scene
import pronounce                                                        # after studio_rules, which makes the older modules importable


@pytest.fixture
def w(monkeypatch, tmp_path):
    return World(monkeypatch, tmp_path)


def planned(central, rows=None, genre="mystery"):
    story, data = build(*(rows or [scene(0, 60), scene(1, 60), scene(2, 60)]))
    data["central"] = central if not callable(central) else central(story)
    return E.plan("x", genre, story, data, "कहानी")


# ---------- P3-02: the explanation is true ----------
def test_a_split_that_was_not_necessary_says_why():
    _, p, _ = plan(scene(0, 110), scene(1, 110))
    assert p["episode_count"] == 2 and "smallest number" not in p["planning_reason"] and "1 episode would also be possible" in p["planning_reason"] and "about 55 words" in p["planning_reason"]


def test_a_necessary_split_says_that_nothing_smaller_passes():
    _, p, _ = plan(*(scene(i, 100) for i in range(3)))
    assert p["episode_count"] == 2 and "No cut into fewer than 2" in p["planning_reason"]


def test_shortening_is_shown_openly():
    _, p, _ = plan(scene(0, 100), scene(1, 110))
    assert [(e["words"], e["words_to_shorten"], e["spoken_words_at_most"]) for e in p["episodes"]] in ([(210, 45, 165)], [(100, 0, 100), (110, 0, 110)])
    assert E.cut_words(235) == 70 and E.cut_words(165) == 0


# ---------- P3-03: the central question ----------
clue = lambda story: " ".join(story.split()[:3])


def test_story_without_a_central_question_goes_back_to_the_writer():
    p, why = planned(dict(question="", clues=[], why="nothing is asked"))
    assert p is None and "no central question" in why
    assert planned(dict(question="", clues=[]), genre="emotional")[0]["episode_count"] == 1               # a quiet morning story may do without


def test_the_central_question_is_named_not_guessed_from_the_order():
    def change(q):
        return lambda story: dict(question=q, clues=[clue(story)])
    assert planned(change("Q2"))[0]["continuity"]["central_question"] == "सवाल 2?"
    with pytest.raises(ValueError):
        planned(change("Q9"))
    for bad in (None, 5, dict(question="Q1"), dict(question=4, clues=[])):
        with pytest.raises(ValueError):
            planned(bad)


@pytest.mark.parametrize("clues", [[], ["हाथी उड़ रहा"], ["चाबी"], [5]])
def test_an_answer_out_of_nowhere_is_refused(clues):
    p, why = planned(dict(question="Q1", clues=clues))
    assert p is None and "comes from nowhere" in why


def test_an_open_side_question_is_allowed_where_the_type_allows_it():
    story, data = build(scene(0, 60), scene(1, 60), scene(2, 60))
    data["scenes"][1]["opens"].append(dict(id="Z", text="क्या वह लौटेगी?"))
    assert E.plan("x", "horror", story, data, "t")[0]["continuity"]["questions_left_open"] == ["क्या वह लौटेगी?"]
    data["central"]["question"] = "Z"
    assert E.plan("x", "horror", story, data, "t")[0] is None


# ---------- P3-04 and P3-05: a filled field is not yet a good one ----------
@pytest.mark.parametrize("key", ["reveal", "contrast", "urgency"])
@pytest.mark.parametrize("text", ["कुछ", "कुछ नया पता चला", "एक अजीब रहस्य", "something new"])
def test_empty_phrases_do_not_count(key, text):
    assert plan(scene(0, 130, **{key: text}))[1] is None


def test_every_check_has_a_level_and_mandatory_ones_stop(monkeypatch):
    _, p, _ = plan(scene(0, 130, emotion=""))
    assert set(p["episodes"][0]["checks"]) == set(E.LEVEL) and p["episodes"][0]["look_at"][0] == "a feeling"
    monkeypatch.setitem(E.LEVEL, "a feeling", "mandatory")
    assert plan(scene(0, 130, emotion=""))[1] is None


def test_open_remarks_reach_the_writer_of_the_scenes(w):
    s = w.run()
    asked = [json.loads(c[3]) for c in w.calls if c[1] == "shots" and '"task"' not in c[3]]
    assert "no word in common" in asked[0]["look_at"] and "Please look at" in report.markdown(s)


# ---------- P3-06: the first ten seconds of the script ----------
def test_our_three_real_parts():
    real = [json.loads((R.HERE / "bank" / f"haveli_{n}.json").read_text(encoding="utf-8")) for n in (2, 3, 4)]
    assert [[r for r, _ in O.check(s)] for s in real] == [[], ["OPENING-002"], []]


def change(number, **values):
    s = copy.deepcopy(PART[1])
    s["shots"][number - 1].update(values)
    return s


def still(s):
    for x in s["shots"][:6]:
        x.update(purpose="build", scene=dict(set="front", actors=[dict(name="raghu", x=.5)]), camera=dict(view="wide"))
    s["beats"]["urgency"]["shot"] = 11
    return s


def test_what_is_wrong_with_a_dull_opening():
    assert {r for r, _ in O.check(still(copy.deepcopy(PART[1])))} == {"OPENING-002", "OPENING-003", "OPENING-004", "OPENING-005"}
    assert O.check(change(1, narration="एक गाँव में रघु नाम का आदमी रहता था।"))[0][0] == "OPENING-001"
    assert "OPENING-006" in {r for r, _ in O.check(change(2, narration="काकी ने उसे इशारे से रोका और कहा कि अंदर मत जाओ वरना बहुत बुरा होगा।"))}
    assert O.check(PART[1]) == [] and O.check(dict(shots=[])) == []


def test_a_dull_opening_is_repaired_before_release(w):
    seen = []

    def shots(user):
        got = w.default("shots", user)
        if '"task":"repair"' not in user and not seen:
            seen.append(1)
            got["shots"][0].update(voices=[dict(who="narrator", text="एक गाँव में चाबी वाला रघु रहता था।")])
        return got
    w.plan["gemini", "shots"] = shots
    s = w.run()
    repair = next(json.loads(c[3]) for c in w.calls if '"task":"repair"' in c[3])
    assert s["status"] == "ready" and "OPENING-001" in repair["mistakes"][0] and [x["n"] for x in repair["repair_these"]] == [1]


# ---------- script style ----------
@pytest.mark.parametrize("extra,word", [(" वह अत्यंत भयभीत थी।", "nobody says"), (" " + " ".join(["चाबी"] * 19) + "।", "for the eye")])
def test_bookish_language_is_refused(extra, word):
    s = draft()
    assert not R.check_story(s) and any(word in m for _, m in R.check_story(dict(s, story=s["story"] + extra)))


# ---------- P3-08: how a story is told takes turns ----------
def test_every_type_has_several_ways_and_they_take_turns(w):
    assert all(len(R.forms_for(g)) >= 4 for g in R.TYPES)
    told = [w.run("horror")["form"] for _ in range(len(R.forms_for("horror")))]
    assert sorted(told) == sorted(R.forms_for("horror"))
    w.run("horror")
    assert "WAY OF TELLING" in [c for c in w.calls if c[1] == "write"][-1][2] and w.store.find("ready")[-1]["genre"] == "horror"


# ---------- P3-09: an old plot in new words ----------
PLOT = dict(place="room", object="key", hides_the_truth="friend", why="protect", twist="helper_is_guilty", ending="confession", feeling="sadness")


def test_an_old_plot_with_new_words_is_refused(w):
    n = []
    w.plan["gemini", "write"] = lambda user: n.append(user) or setattr(w, "tag", len(n)) or draft(len(n), build=dict(PLOT, feeling=["fear", "hope", "relief", "shock"][len(n) % 4]) if len(n) < 3 else dict(PLOT, twist="dead_is_alive", object="ring", ending="escape"))
    a, b = w.run("horror"), w.run("mystery")
    assert a["status"] == b["status"] == "ready" and "old plot in new words" in b["notes"][0] and b["build"]["twist"] == "dead_is_alive" and len(n) == 3
    assert "do not use the same twist" in n[1] and "helper_is_guilty, friend, key" in n[1]


def test_unknown_or_missing_structure_is_never_compared():
    assert R.blocks(dict(PLOT, twist="aliens")) == {k: v for k, v in PLOT.items() if k != "twist"} and R.blocks(5) == {}
    assert R.same_build(PLOT, PLOT) == 7 and R.same_build(R.blocks(dict(PLOT, twist="x")), PLOT) == 0 and R.same_build({}, {}) == 0


# ---------- P3-07: length and pronunciation ----------
@pytest.mark.parametrize("words,shots,measured", [(151, 16, 61.8), (146, 16, 58.4), (158, 18, 65.9)])
def test_estimate_agrees_with_the_real_voice(words, shots, measured):
    assert abs(R.seconds(words, shots) - measured) / measured < .04


@pytest.mark.parametrize("text,said", [("20 साल बाद", "बीस साल बाद"), ("रात के 2:30 बजे", "रात के ढाई बजे"), ("3:45 बजे", "पौने चार बजे"), ("4:15 बजे", "सवा चार बजे"), ("5:30 बजे", "साढ़े पाँच बजे"), ("7:00 बजे", "सात बजे"), ("12:10 पर", "बारह बजकर दस मिनट पर"),
                                       ("₹500 दो", "पाँच सौ रुपये दो"), ("1998 में", "उन्नीस सौ अट्ठानवे में"), ("2,50,000", "दो लाख पचास हज़ार"), ("1001", "एक हज़ार एक"), ("50%", "पचास प्रतिशत"), ("२५", "पच्चीस"),
                                       ("वह आई", "वो आई"), ("वहाँ यहाँ", "वहाँ यहाँ"), ("Dr. शर्मा", "डॉक्टर शर्मा"), ("उसने कहा, \"रुको!\"", "उसने कहा, रुको!"), ("रात… फिर", "रात, फिर"), ("0", "शून्य")])
def test_what_the_voice_is_given(text, said):
    assert pronounce.spoken(text) == said


def test_numbers_are_complete_and_ordinary_text_is_untouched():
    assert len(pronounce.ONES) == 100 == len(set(pronounce.ONES))
    for part in PART[1:]:
        for shot in part["shots"]:
            text = shot["narration"]
            assert R.words(pronounce.spoken(text)) == [{"वह": "वो", "यह": "ये"}.get(x, x) for x in R.words(text)]


@pytest.mark.parametrize("before,after", [("pˈʌhəlˌeː", "pˈɛhlˌeː"), ("ʃˈʌhəɾ", "ʃˈɛhɛɾ"), ("bˈʌhən", "bˈɛhɛn"), ("ɾˌəhaː", "ɾˌəhaː"), ("nˈʌhĩ", "nˈʌhĩ"), ("ɾəhˈʌsjə", "ɾəhˈʌsjə")])
def test_corrected_sounds(before, after):
    assert pronounce.sounds(before) == after


# ---------- the film itself ----------
def test_long_openings_get_a_second_look(monkeypatch):
    pytest.importorskip("cairocffi"), pytest.importorskip("soundfile")
    import engine
    monkeypatch.setitem(engine.ST_, "types", {"raghu": "man", "kaki": "old_woman"})
    shot = dict(scene=dict(set="front", actors=[dict(name="raghu", hold="lantern")], fx=["window_lit"]), camera=dict(view="wide"))
    clips = [dict(who="narrator", t=.12, d=1.6), dict(who="narrator", t=1.9, d=1.8)]
    S = dict(t0=0, t1=4, d=4, u=3, clips=clips)
    assert abs(engine.cut_at(shot, S) - 1.84) < .01 and engine.second_view(shot, S, dict(raghu=(700, 1)), "front")[2] > 3        # between the two sentences, and to the window
    assert engine.cut_at(shot, dict(S, d=2.2)) is None and engine.cut_at(shot, dict(S, t0=20)) is None and engine.cut_at(shot, dict(S, scare=3)) is None
    assert engine.cut_at(dict(scene=dict(set="room", insert=dict(prop="key"))), S) is None
    monkeypatch.setitem(engine.ST_, "story", dict(shots=[shot]))
    pos = dict(raghu=(700, 1), kaki=(900, .95))
    two = dict(scene=dict(set="front", actors=[dict(name="raghu"), dict(name="kaki", mood="scared")], fx=[]), camera=dict(view="medium"))
    x, _, z = engine.cam_of(two, S, pos, "front")
    assert all(abs(px - x) + 60 < 540 / z for px, _ in pos.values())      # nobody's face is cut in half


def test_opening_measurement(tmp_path):
    pytest.importorskip("cv2")
    import qa_opening
    if subprocess.run(["which", "ffmpeg"], capture_output=True).returncode:
        pytest.skip("no ffmpeg")
    def film(name, parts):
        args = [x for color, seconds in parts for x in ("-f", "lavfi", "-i", f"color={color}:s=270x480:r=30:d={seconds}")]
        subprocess.run(["ffmpeg", "-y", "-v", "error", *args, "-f", "lavfi", "-i", "sine=300:d=10", "-filter_complex", "".join(f"[{i}:v]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=1[v]", "-map", "[v]", "-map", f"{len(parts)}:a", "-pix_fmt", "yuv420p", str(tmp_path / name)], check=True)
        return qa_opening.measure(str(tmp_path / name))
    dull = film("a.mp4", [("black", 5), ("gray", 5)])
    assert dull["pictures"] == 2 and dull["longest_picture"] == 5 and {"first_picture_light", "pictures", "longest_picture", "still"} <= set(dull["weak"])
    lively = film("b.mp4", [("gray", 2), ("white", 2), ("gray", 2), ("white", 2), ("gray", 2)])
    assert lively["pictures"] == 5 and "pictures" not in lively["weak"] and "first_word" not in lively["weak"]


def test_no_part_label_on_a_complete_story():
    text = (R.HERE / "engine.py").read_text(encoding="utf-8")
    assert "if st['series'].get('of',1)>1 else None" in text and "ez(t,-.05,.25)" not in text


def test_the_private_copy_holds_everything_that_is_needed_to_continue(w):
    s = report.structured(w.run())
    assert {"form", "build", "refusals", "faith_open", "techniques_used", "spent"} <= set(s) and s["spent"]["calls"] > 5
