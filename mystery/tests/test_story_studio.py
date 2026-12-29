import pytest
from mystery.story_studio import Decision, Hold, Usage, Unavailable, develop, next_genre

YES = Decision(True, "Clues explain the ending")
NO = Decision(False, "Explain why the deadline matters")


def write(genre, previous, feedback):
    return previous + genre


def split(story):
    return [{"reveal": str(i)} for i in range(4)]


def down(*args):
    raise Unavailable()


def test_rotation():
    assert list(map(next_genre, [None, "horror", "mystery", "suspense"])) == [
        "horror", "mystery", "suspense", "horror"]


@pytest.mark.parametrize("usage,expected", [
    (None, "groq"), (lambda: Usage(80, 20), "groq"),
    (lambda: Usage(70, 70), "groq"), (lambda: Usage(70, 49), "claude")])
def test_buffer(usage, expected):
    providers = dict.fromkeys(["claude", "groq"], lambda *_: YES)
    result = develop(write, providers, split, usage=usage)
    assert result.history == ((expected, YES),)


def test_rejection_rewrites_then_outage_preserves_context():
    def critic(rubric, draft, history):
        if history:
            raise Unavailable()
        return NO

    def revise(genre, previous, feedback):
        if previous:
            assert feedback == NO.feedback
        return previous + "new"

    def backup(rubric, draft, history):
        assert history == (("claude", NO),) and draft == "newnew"
        return YES

    result = develop(revise, dict(claude=critic, groq=down, cloudflare=backup),
                     split, usage=lambda: Usage(70, 40))
    assert result.status == "plan_ready" and len(result.parts) == 4


def test_stop_after_three_rewrites():
    result = develop(write, dict(groq=lambda *_: NO, cloudflare=lambda *_: YES), None)
    assert result.status == "revision_limit" and len(result.history) == 4
    assert not result.parts


def test_outage():
    assert develop(write, dict(groq=down, cloudflare=down), None).status == "review_unavailable"


def test_invalid_response_does_not_fall_back():
    with pytest.raises(Hold):
        develop(write, dict(groq=lambda *_: Decision("false", "bad"), cloudflare=lambda *_: YES), split)


@pytest.mark.parametrize("parts", [[], [{"reveal": "same"}] * 4])
def test_invalid_plan(parts):
    with pytest.raises(Hold):
        develop(write, dict(groq=lambda *_: YES), lambda _: parts)


@pytest.mark.parametrize("reject", ["claude", "groq", "cloudflare"])
def test_independent_opening_panel_and_lead_recheck(reject):
    calls = []

    def critic(name):
        def check(rubric, draft, history):
            calls.append(name)
            if not history:
                assert draft == "first"
                return NO if name == reject else YES
            assert name == "claude" and draft == "second" and len(history) == 3
            return YES
        return check

    def revise(genre, previous, feedback):
        if not previous:
            return "first"
        assert feedback == reject + ": " + NO.feedback
        return "second"

    result = develop(revise, {n: critic(n) for n in ["claude", "groq", "cloudflare"]},
                     split, usage=lambda: Usage(36, 0), panel=True)
    assert calls == ["claude", "groq", "cloudflare", "claude"]
    assert result.story == "second" and result.status == "plan_ready"


def test_outage_does_not_cancel_panel_objections():
    notes = []
    def writer(genre, draft, feedback):
        notes.append(feedback)
        return draft + "x"
    result = develop(writer, dict(claude=down, groq=lambda *_: NO, cloudflare=lambda *_: NO),
                     None, usage=lambda: Usage(36, 0), panel=True)
    assert result.status == "revision_limit" and not result.parts
    assert "groq:" in notes[1] and "cloudflare:" in notes[1]
    assert [n for n, _ in result.history] == ["groq", "cloudflare", "groq", "groq", "groq"]
