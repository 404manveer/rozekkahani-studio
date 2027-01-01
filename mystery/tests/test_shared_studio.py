"""Structural test data only: no stored sample stories or video assets."""
import copy
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from mystery import studio_morning as morning, studio_preview as preview, studio_rules as R
from mystery import private_state
from mystery.studio_store import Changed, connect
from mystery.story_studio import Hold, Malformed
from mystery.validate_style import check as style
from mystery.check import problems as evening
from research_engine.store import Research
from research_engine.retrieve import context

ROOT = Path(__file__).resolve().parents[2]


def test_genre_specific_ghost_requirement():
    st = dict(shots=[dict(narration="मैं", voices=[dict(who="narrator", text="मैं")])],
              cast={"a": {"type": "man"}})
    for genre in R.TYPES:
        st["genre"] = genre
        assert ("STYLE-008" in {x[0] for x in style(st)}) == (genre == "horror")
    assert "STYLE-008" not in {x[0] for x in evening(st)}
    st["genre"] = "horror"
    # Run through the renderer's shared gateway, not just a private helper.
    assert "STYLE-008" in {x[0] for x in evening(st)}


def test_hold_for_malformed_state_and_version_conflict():
    db = connect(":memory:")
    state = dict(queue=[], plan=None, part=1, told=[], ready={}, history=[], posted=[])
    with pytest.raises(Changed):
        private_state.read(db)
    assert private_state.initialize(db, state, 1)
    assert not private_state.initialize(db, dict(state, part=2), 2)
    assert private_state.read(db) == (1, state)
    assert private_state.save(db, 1, dict(state, part=2), 3) == 2
    with pytest.raises(Changed):
        private_state.save(db, 1, state, 4)
    assert private_state.read(db)[1]["part"] == 2


def ready_db():
    db = connect(":memory:")
    for seq, genre in enumerate(("emotional", "mystery"), 1):
        db.db.run("INSERT INTO stories(id,genre,status,stage,idea_key,seq,created,updated,data) VALUES(?,?,'ready','done',?,?,?,?,?)",
                  genre, genre, genre, seq, 0, 0, "{}")
        db.db.run("INSERT INTO episodes(story_id,part,status,text_key,title,script) VALUES(?,1,'ready',?,?,?)",
                  genre, genre, genre, "{}")
    return db


def test_queue_cannot_cross_slots_or_change_evening_rotation():
    db = ready_db()
    assert db.queue("morning")[0]["story_id"] == "emotional"
    assert db.coverage("morning")["prepared"] == 1
    assert db.coverage()["prepared"] == 1
    assert db.last_genre() == "mystery"
    assert db.take("evening", 11)["story_id"] == "mystery"
    assert db.take("morning", 12, slot="morning")["story_id"] == "emotional"


def test_morning_research_uses_only_matching_non_suspense_techniques():
    store = Research(connect(":memory:").db, lambda: 1000)
    store.sync_library()
    ctx = context(store, "emotional", seed=10)
    rows = [t for group in ctx["chosen"].values() for t in group]
    assert rows
    assert all("emotional" in t["genres"] and t["kind"] != "suspense" for t in rows)


def fields():
    # Token-level data, not a narrative. The Director receives readable field shapes.
    source = " ".join(("मैं " + " ".join("शब्द" + str(i) for i in range(k, k+7)) + "।") for k in range(0, 112, 7))
    p = dict(text=source, title="शीर्षक", part=1)
    s = dict(id="emo-test", genre="emotional", title="शीर्षक", cast={"person": {"type": "boy"}}, parts=[p])
    chars = {"person": "a young Indian boy with black hair and a blue cotton shirt"}
    rows = [dict(n=i, size=morning.SIZES[(i-1) % 4], characters=["person"], angle="eye level",
                 action="sitting on a wooden bench with an open notebook", lighting="warm light")
            for i in range(1, len(morning.spoken_lines(source))+1)]
    return s, p, dict(characters=chars, shots=rows)


def test_morning_build_keeps_every_approved_word_and_does_not_double_hook(tmp_path):
    s, p, visual = fields()
    script = morning.compile_episode(s, p, visual)
    assert morning.problems(script, p["text"]) == []
    assert " ".join(x["narration"] for x in script["shots"]) == p["text"]
    story, output = tmp_path / "in.txt", tmp_path / "out.json"
    story.write_text(morning.to_text(script), encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT/"engine_patch/to_story_json.py"), str(story), str(tmp_path), str(output)], check=True)
    actual = " ".join(x["text"] for x in json.loads(output.read_text())["shots"])
    assert actual == p["text"].replace("।", ".")
    script["shots"][0]["narration"] = "परिवर्तन"
    assert morning.problems(script, p["text"])[0][0] == "MORNING-002"


@pytest.mark.parametrize("kind", ["missing", "duplicate", "foreign_cast", "identity"])
def test_bad_morning_visual_directions_rejected(kind):
    s, p, visual = fields()
    identity = copy.deepcopy(visual["characters"])
    if kind == "missing":
        visual["shots"].pop()
    elif kind == "duplicate":
        visual["shots"][1]["n"] = 1
    elif kind == "foreign_cast":
        visual["shots"][0]["characters"] = ["unknown"]
    else:
        visual["characters"]["person"] += " changed"
    with pytest.raises(Malformed):
        morning.compile_episode(s, p, visual, identity)


def test_preview_is_read_only_and_refuses_wrong_lane():
    class ReadOnly:
        def load(self, ident):
            return dict(id=ident, genre="emotional", status="ready", stage="done")
    with pytest.raises(Hold):
        preview.ready_script(ReadOnly(), "emo-test", 1, "evening")
    with pytest.raises(Hold):
        preview.ready_script(ReadOnly(), "emo-test", 1, "morning")


def test_private_workflow_has_no_artifacts_or_publisher():
    preparation = (ROOT / ".github/workflows/shared-studio-preview.yml").read_text()
    assert "contents: read" in preparation
    assert "upload-artifact" not in preparation and "video-ready" not in preparation
    morning_test = (ROOT / ".github/workflows/test-engine.yml").read_text()
    assert "studio_preview export --slot morning" in morning_test
    assert "upload-artifact" not in morning_test
    evening_test = (ROOT / ".github/workflows/evening-reel.yml").read_text()
    assert "studio_preview export --slot evening" in evening_test
    assert "if: github.event_name == 'workflow_dispatch' && startsWith(inputs.story, 'studio:')" in evening_test

def test_private_preview_automatically_routes_without_publishing():
    caller = (ROOT / ".github/workflows/shared-studio-preview.yml").read_text()
    assert "needs.prepare.outputs.slot == 'morning'" in caller
    assert "needs.prepare.outputs.slot == 'evening'" in caller
    assert "studio_preview prepare --genre" in caller and "--selection" in caller
    assert caller.count("narrator: ananya") == 2
    assert "private-voice-preview.yml" not in caller
    for name in ("private-evening-preview", "test-engine"):
        flow = (ROOT / f".github/workflows/{name}.yml").read_text()
        assert "workflow_call:" in flow and "contents: read" in flow
        assert "upload-artifact" not in flow and "video-ready" not in flow
        assert "secrets.OWNER_CHAT_ID" in flow and "persist-credentials: false" in flow


def test_ready_reuse_never_crosses_slot_or_skips_clearance(monkeypatch, tmp_path):
    class Store:
        def find(self, *states):
            assert states == ("ready",)
            return [
                dict(id="other-slot", genre="horror", created=4),
                dict(id="invalid", genre="lesson", created=3),
                dict(id="valid", genre="motivation", created=2),
            ]
    attempted = []
    def gate(store, ident, part, slot):
        attempted.append((ident, part, slot))
        if ident == "invalid":
            raise Hold("open editorial issues")
    monkeypatch.setattr(preview, "ready_script", gate)
    selected = tmp_path / "selection"
    assert preview.prepare(Store(), "lesson", selected, reuse_ready=True)
    assert selected.read_text() == "valid\nmorning\n"
    assert attempted == [("invalid", 1, "morning"), ("valid", 1, "morning")]


def test_resume_only_does_not_make_a_new_story():
    class Store:
        released = False
        def lease(self, *args): return True
        def unlease(self, *args): self.released = True
        def find(self, *args): return []
    store = Store()
    assert not preview.prepare(store, "lesson", resume_only=True)
    assert store.released


def test_resume_only_respects_future_cooldown(monkeypatch):
    monkeypatch.setattr(preview.time, "time", lambda: 100)
    class Store:
        released = False
        def lease(self, *args): return True
        def unlease(self, *args): self.released = True
        def find(self, *args):
            return [dict(genre="lesson", status="paused", next_try=200)]
    store = Store()
    assert not preview.prepare(store, "lesson", resume_only=True)
    assert store.released


def test_private_diagnostic_exposes_no_story_or_raw_provider_content():
    class Store:
        def find(self, *args):
            return [dict(genre="lesson", status="paused", stage="review",
                         next_try=200, reason="PRIVATE WORDS",
                         id="PRIVATE ID", fallbacks=[dict(provider="groq/model",
                         kind="quota", detail="PRIVATE TOKEN")])]
    out = []
    ai = SimpleNamespace(why_not=lambda provider: "cooling down" if provider == "groq" else "PRIVATE RAW DETAIL")
    preview.diagnostic(Store(), "lesson", 100, ai, out.append)
    log = "\n".join(out)
    assert "cooldown active" in log
    assert "stage=review" in log
    assert "groq / quota" in log
    assert "Provider groq: cooling down" in log
    assert "PRIVATE" not in log


def test_visual_failure_classification_does_not_copy_private_payload():
    assert preview.safe_visual_failure("vary the shot framing") == "SHOT_FRAMING"
    assert preview.safe_visual_failure("morning plan failed: MORNING-008, MORNING-007") == "MORNING-008, MORNING-007"
    assert preview.safe_visual_failure("morning plan failed: MORNING-008, PRIVATE WORDS") == "UNCLASSIFIED"
    assert preview.safe_visual_failure("private story text") == "UNCLASSIFIED"


def test_repeated_camera_framing_is_repaired_without_rewriting():
    s, p, visual = fields()
    for row in visual["shots"]:
        row["size"] = "medium shot"
    script = morning.compile_episode(s, p, visual)
    assert morning.problems(script, p["text"]) == []
    assert " ".join(x["narration"] for x in script["shots"]) == p["text"]
    assert all(a["size"] != b["size"] for a,b in zip(script["shots"],script["shots"][1:]))
    assert all(x["action"] == y["action"] and x["characters"] == y["characters"]
               for x,y in zip(script["shots"], visual["shots"]))


def test_exact_cast_and_count_remain_hard_gates():
    s, p, visual = fields()
    bad = copy.deepcopy(visual)
    bad["characters"]["unknown"] = "a young Indian boy wearing a blue shirt"
    with pytest.raises(Malformed, match="approved cast"):
        morning.compile_episode(s, p, bad)
    visual["shots"].pop()
    with pytest.raises(Malformed, match="numbered spoken line"):
        morning.compile_episode(s, p, visual)
    assert "expected_shot_count" in morning.repair_hint(Malformed("one visual direction per numbered spoken line"))
    assert "required_character_keys" in morning.repair_hint(Malformed("visual identity must match the approved cast"))


def test_resume_only_refuses_multiple_saved_stories():
    class Store:
        released = False
        def lease(self, *args): return True
        def unlease(self, *args): self.released = True
        def find(self, *args):
            return [dict(genre="lesson", status="working")] * 2
    store = Store()
    assert not preview.prepare(store, "lesson", resume_only=True)
    assert store.released


def test_visual_retry_receives_fixed_correction():
    from mystery.studio_flow import Studio
    class AI:
        def __init__(self): self.requests = []
        def why_not(self, provider): return ""
        def too_long(self, *args): return ""
        def ask(self, provider, system, user, **kwargs):
            self.requests.append(user)
            return SimpleNamespace(data=len(self.requests), provider=provider, model="mock",
                                   tokens_in=1, tokens_out=1, seconds=1)
        def _note(self, *args): pass
    ai = AI()
    def validate(data):
        if data == 1:
            raise Malformed("one visual direction per numbered spoken line")
        return data
    studio = Studio(None, ai)
    got, _ = studio.ask_writer({}, ("system", "user", validate, 100), warmth=.3,
                                judged=False, repair_hint=morning.repair_hint)
    assert got == 2
    assert len(ai.requests) == 2
    assert "expected_shot_count" in ai.requests[1]


def test_renderer_replan_is_one_time_and_preserves_approved_text():
    source = " ".join(["शब्द"] * 220) + "।"
    s = dict(status="paused", stage="shots", genre="lesson", drafts=[dict(story=source)],
             parts=[dict(text=source)], plan=dict(episode_count=1), budget=dict(calls=9),
             fallbacks=[dict(stage="shots", detail="morning plan failed: MORNING-007")])
    assert preview.needs_renderer_replan(s)
    assert not preview.needs_renderer_replan(dict(s, status="held", hold="safety"))
    assert not preview.needs_renderer_replan(dict(s, fallbacks=[]))
    old = copy.deepcopy(s)
    engine = SimpleNamespace(_gate=lambda row: None, save=lambda row: None)
    preview.replan_for_renderer(engine, s)
    assert s["drafts"] == old["drafts"] and s["budget"] == old["budget"]
    assert s["renderer_previous_plan"] == old["plan"] and s["stage"] == "split"
    assert s["fallbacks"] == old["fallbacks"]
    assert not preview.needs_renderer_replan(dict(s, status="paused", stage="shots"))


def test_director_required_lexical_concept_is_exposed_and_repaired():
    s, p, visual = fields()
    p["text"] = p["text"].replace("मैं", "सुबह", 1)
    assert morning.visual_requirements(morning.spoken_lines(p["text"])[0], 1)["required"][0]["id"] == "morning"
    with pytest.raises(morning.DirectorPlanMalformed) as err:
        morning.compile_episode(s, p, visual)
    error = err.value
    assert "MORNING-008/1:CONCEPT-MORNING" in str(error)
    assert "morning light" in morning.repair_hint(error)
    assert preview.safe_visual_failure(str(error)) == str(error).removeprefix("morning plan failed: ")
    assert preview.safe_visual_failure(str(error) + " private text") == "UNCLASSIFIED"
    visual["shots"][0]["lighting"] = "morning light"
    script = morning.compile_episode(s, p, visual)
    assert morning.problems(script, p["text"]) == []
    assert " ".join(x["narration"] for x in script["shots"]) == p["text"]


def test_director_uses_explicit_shot_cast_not_guessed_name():
    from director.plan import build
    s, p, visual = fields()
    # A registry name is also a common noun appearing in the visual action.
    s["cast"]["bench"] = {"type": "boy"}
    visual["characters"]["bench"] = "a young Indian boy with black hair and a red cotton shirt"
    visual["shots"][0]["characters"] = []
    script = morning.compile_episode(s, p, visual)
    actual = build(morning.to_text(script))
    assert actual["shots"][0]["characters"] == []
    assert [c["name"] for c in actual["shots"][1]["characters"]] == ["person"]
    assert morning.problems(script, p["text"]) == []


def test_summary_labels_slot_and_does_not_promise_a_retry():
    from mystery.studio_report import summary
    row = dict(title="", genre="lesson", status="paused", stage="shots", revision=0,
               id="test", drafts=[], reviews=[], issues=[], next_try=1798696140)
    assert "Morning Story Review" in summary(row) and "Evening" not in summary(row)
    assert "eligible after " in summary(row) and "IST" in summary(row)
    assert "continues by itself" not in summary(row)
    assert "Evening Story Review" in summary(dict(row, genre="horror"))


def test_exact_ready_recovery_never_substitutes_a_different_genre(monkeypatch):
    class Store:
        def find(self, *states):
            return [dict(id="lesson1", genre="lesson", created=2),dict(id="motivation1",genre="motivation",created=3)]
    monkeypatch.setattr(preview, "ready_script", lambda *args: None)
    assert preview.select_ready(Store(), "lesson", exact_genre=True) == ("lesson1","morning")
    assert preview.select_ready(Store(), "emotional", exact_genre=True) is None
    class Ambiguous(Store):
        def find(self, *states):
            return super().find(*states)+[dict(id="lesson2",genre="lesson",created=4)]
    assert preview.select_ready(Ambiguous(), "lesson", exact_genre=True) is None
