"""One rule at a time. The inputs are bare fields, not stories."""
from pathlib import Path

from validate_style import check


def codes(st):
    return {r for r, _ in check(st)}


def shot(narration="", **more):
    return dict(dict(narration=narration, voices=[dict(who="narrator", text=narration)], scene={}), **more)


def test_empty():
    assert codes({}) == {"STYLE-001"}


def test_first_person():
    assert "STYLE-002" in codes(dict(shots=[shot("वह")] * 5))
    assert "STYLE-002" not in codes(dict(shots=[shot("मैं")] * 5))


def test_rule_is_told_then_broken():
    shots = [shot()] * 10
    beats = lambda a, b: dict(rule=dict(shot=a, what="x"), rule_broken=dict(shot=b, what="y"))
    assert "STYLE-003" in codes(dict(shots=shots))
    assert "STYLE-003" in codes(dict(shots=shots, beats=beats(6, 7)))
    assert "STYLE-003" in codes(dict(shots=shots, beats=beats(3, 2)))
    assert "STYLE-003" not in codes(dict(shots=shots, beats=beats(2, 6)))


def test_two_or_three_clues():
    shots = [shot("क ख")] * 6
    clue = lambda k: dict(shot=k, evidence="क")
    assert "STYLE-004" in codes(dict(shots=shots, clues=[clue(1)]))
    assert "STYLE-004" not in codes(dict(shots=shots, clues=[clue(1), clue(2)]))
    assert "STYLE-004" in codes(dict(shots=shots, clues=[clue(k) for k in (1, 2, 3, 4)]))
    assert "STYLE-004" in codes(dict(shots=shots, clues=[clue(1), clue(5)], beats=dict(final_reveal=dict(shot=4))))


def test_no_lesson():
    assert "STYLE-006" in codes(dict(shots=[shot(purpose="lesson")]))
    assert "STYLE-006" not in codes(dict(shots=[shot()]))


def test_last_part_ends_on_a_shock():
    last = dict(part=2, of=2)
    assert "STYLE-007" in codes(dict(shots=[shot()], series=last))
    assert "STYLE-007" not in codes(dict(shots=[shot(scene=dict(scare=True))], series=last))


def test_the_ghost_is_real():
    assert "STYLE-008" in codes(dict(shots=[shot()], cast=dict(a=dict(type="man"))))
    assert "STYLE-008" not in codes(dict(shots=[shot()], cast=dict(a=dict(type="white_lady"))))
    assert "STYLE-008" in codes(dict(shots=[shot(scene=dict(actors=[dict(do="reveal")]))], cast=dict(a=dict(type="white_lady"))))


def test_a_test_run_leaves_nothing_public():
    "a public repository: artifacts and logs are readable by others"
    root = Path(__file__).resolve().parents[2]
    flow = (root / ".github/workflows/evening-reel.yml").read_text(encoding="utf-8")
    keep = flow[flow.index("- name: Keep the reel for posting"):flow.index("- name: Send it to Telegram")]
    assert "if: github.event_name != 'workflow_dispatch'" in keep
    assert 'print("today: part"' in (root / "mystery/episode.py").read_text(encoding="utf-8")
