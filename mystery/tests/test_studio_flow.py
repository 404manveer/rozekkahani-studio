import json
import re
import threading

import pytest

from mystery import studio, studio_flow as flow, studio_providers as P, studio_report as report, studio_rules as R
from mystery.story_studio import AuthFailed, BadConfig, Hold, Malformed, Outage, Quota, Refusal
from mystery.studio_store import Changed, SQLite, Store, connect, scrub
from mystery.tests.studio_fakes import World, draft, issue, review, story

N = 3                                  # the pretend story of the fakes needs three episodes


@pytest.fixture
def w(monkeypatch, tmp_path):
    return World(monkeypatch, tmp_path)


def always(x):
    return lambda user: x


# ---------- the good path ----------


# ---------- writers failing ----------


def test_retries_are_bounded_with_growing_pauses(w):
    w.plan["groq"] = always(Outage("503"))
    with pytest.raises(Outage):
        w.ai.ask("groq", "s", "u", room=100)
    assert len(w.calls) == 3 and w.clock.slept == [6.0, 12.0]           # 4 s and 8 s plus the random part
    with pytest.raises(Quota):
        w.ai.ask("groq", "s", "u", room=100)                            # cooling down: not even asked
    assert len(w.calls) == 3


def test_retry_after_is_respected_and_long_waits_become_a_cooldown(w):
    w.plan["groq"] = [Quota("429", 20), dict(a=1)]
    assert w.ai.ask("groq", "s", "u", room=100).data == dict(a=1) and w.clock.slept[0] >= 20
    w.plan["groq"] = [Quota("429", 900)]
    with pytest.raises(Quota):
        w.ai.ask("groq", "s", "u", room=100)
    assert w.store.cooling("groq/openai/gpt-oss-120b", w.clock.now + 800)


def test_login_and_setup_errors_are_not_retried_and_told_apart(w):
    w.plan["groq"] = always(AuthFailed("401"))
    with pytest.raises(AuthFailed):
        w.ai.ask("groq", "s", "u")
    assert len(w.calls) == 1
    w.plan["gemini"] = [BadConfig("404"), dict(ok=1)]
    assert w.ai.ask("gemini", "s", "u").model == "gemini-3.8-flash"     # a removed model: the next one


def test_a_refusal_stops_the_story_and_no_other_writer_is_asked(w):
    w.plan["gemini", "write"] = [dict(refusal="not safe")]
    s = w.run()
    assert s["status"] == "held" and s["hold"] == "safety" and [c[0] for c in w.calls] == ["gemini"]
    assert "Nothing to retry" in w.studio.owner(dict(action="retry", story_id=s["id"], note=""))
    assert "cannot skip" in w.studio.owner(dict(action="approve", story_id=s["id"], note=""))


# ---------- independence ----------


def test_no_independent_reviewer_holds_and_never_approves(w):
    w.usage = "missing"
    w.monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN")
    w.monkeypatch.delenv("CF_API_TOKEN")
    w.plan["gemini", "write"] = always(Outage("503"))
    s = w.run()                                                         # only Groq could write, and only Groq could judge
    assert s["status"] == "paused" and "independent" in s["reason"] and not s["drafts"]        # Gemini may come back
    s["drafts"], s["stage"], s["cast"] = [dict(draft(), revision=0, repair=0, code_check=[], writer=dict(provider="groq", model="openai/gpt-oss-120b"))], "review", {}
    s = w.studio.resume(s)
    assert s["status"] == "held" and "independent" in s["reason"] and not s["reviews"] and not w.store.stock()


def test_same_brain_at_another_host_is_not_independent(w):
    assert P.family("cloudflare", "@cf/openai/gpt-oss-120b") == P.family("groq", "openai/gpt-oss-120b") == "gpt-oss"
    w.monkeypatch.setitem(P.MODELS, "cloudflare", ["@cf/openai/gpt-oss-120b"])
    s = dict(drafts=[dict(writer=dict(provider="groq", model="openai/gpt-oss-120b"))], scripts=[])
    assert w.studio.independent(s) == ["claude"]


# ---------- Claude protection ----------


def test_real_usage_reading(monkeypatch):
    now = 1_800_000_000
    monkeypatch.setattr(P.net.time, "time", lambda: now)
    def state(**x):
        monkeypatch.setenv("STUDIO_USAGE_JSON", json.dumps(dict(dict(weekly=50, session=30, at=now - 60, expires=now + 900), **x)))
        return P.net.usage_state()["state"]
    assert [state(), state(weekly=80), state(session=70), state(at=now - 901), state(at=now + 50)] == ["ok", "over", "over", "stale", "stale"]
    monkeypatch.delenv("STUDIO_USAGE_JSON")
    monkeypatch.delenv("STUDIO_USAGE_FILE", raising=False)
    assert P.net.usage_state()["state"] == "missing"


def test_no_paid_claude_key_is_ever_used():
    code = "".join((flow.R.HERE / n).read_text(encoding="utf-8") for n in ("studio_flow.py", "studio_providers.py", "studio.py"))
    assert "ANTHROPIC_API_KEY" not in code


def test_studio_allowance_leaves_room_for_the_live_channel(w):
    w.store.add_usage("cloudflare", w.clock.now, 10, 10, neurons=2500)
    assert "allowance" in w.ai.why_not("cloudflare")
    assert max(P.BUDGET["cloudflare"]["neurons"], 0) < 10000 and P.BUDGET["groq"]["tokens"] < 200000


def test_groq_minute_limit_is_paced(w):
    w.plan["groq"] = always(dict(a=1))
    for _ in range(3):
        w.ai.ask("groq", "s" * 3500, "u", room=3000)
    assert sum(w.clock.slept) >= 50
    with pytest.raises(Quota):
        w.ai.ask("groq", "s", "u", room=9000)


# ---------- reviews ----------


def test_still_broken_beats_solved_and_revisions_end(w):
    bad = issue()
    w.plan["groq", "review"] = [review(False, 70, [bad])]
    w.plan["claude", "review"] = lambda user: review(False, 80, checked=[(i["id"], False) for i in json.loads(user)["raised_before"]], issues=[] if "P1" in user else [bad])
    s = w.run()
    assert s["status"] == "rejected" and s["revision"] == 3 and len(s["drafts"]) == 4 and not w.store.stock()
    assert len([r for r in s["reviews"] if r["revision"]]) == 3 and "revision limit" in s["reason"]


@pytest.mark.parametrize("answer", ["yes, great story!", {"approved": "true"}, {"approved": True}, {"approved": True, "scores": {k: 999 for k in R.WEIGHTS}}])
def test_invalid_review_is_never_a_yes(w, answer):
    for p in P.REVIEWERS:
        w.plan[p, "review"] = always(answer)
    s = w.run()
    assert s["status"] == "paused" and not s["reviews"] and not w.store.stock()


def test_a_no_is_not_replaced_by_asking_somebody_else(w):
    no = lambda user: review(False, 60, [] if "P1" in user else [issue()], [(i["id"], False) for i in json.loads(user)["raised_before"]])
    w.plan["claude", "review"] = no
    s = w.run()
    assert [r["provider"] for r in s["reviews"] if r["revision"]] == ["claude"] * 3 and s["status"] == "rejected"


# ---------- code checks ----------
def test_code_checks_come_before_any_review_and_are_limited(w):
    n = []
    w.plan["gemini", "write"] = lambda user: n.append(1) or draft(1, story=story(1, len(n)).replace("राजू", "खून"))
    s = w.run()
    assert s["status"] == "rejected" and not w.who("review") and len(w.who("write")) == 4
    assert "cannot skip" in w.studio.owner(dict(action="approve", story_id=s["id"], note=""))


@pytest.mark.parametrize("change,kind", [
    (dict(story="एक बार की बात है। " + story()), "hook"), (dict(story=story() + " लाइक करें।"), "interaction"), (dict(story=story() + " आपके कमेंट से अगला भाग बनेगा।"), "interaction"),
    (dict(story=story() + " इस कहानी से हमें सीख मिलती है।"), "ending"), (dict(staging=[dict(place="castle", action="fly", object="")] * 4), "staging"), (dict(cast={"a": {"type": "robot"}}), "staging")])
def test_rules_in_code(change, kind):
    assert R.check_story(draft()) == [] and kind in [k for k, _ in R.check_story(draft(**change))]


def test_every_writer_and_reviewer_gets_the_four_principles():
    for text in [R.writer_rules(g) for g in R.RULES["genre_brief"]] + [R.reviewer_rules(p) for p in P.REVIEWERS]:
        assert all(x in text for x in ("NEW REVEAL", "CONTRAST", "URGENCY", "PROOF"))
    assert R.threshold() == 85 and sum(R.WEIGHTS.values()) == 100


# ---------- rotation and story types ----------


# ---------- reserve ----------
def refill(w, **more):
    w.fresh()
    return studio.refill(w.store, w.ai, clock=w.clock, notify=lambda s: None, say=lambda t: w.said.append(t), **more)


@pytest.fixture
def r(w):
    w.said = []
    return w


def test_unfinished_and_rejected_stories_never_count(r):
    r.plan["claude", "review"] = lambda user: review(False, 50, [issue(kind="plot_hole", severity="critical")], [(i["id"], False) for i in json.loads(user)["raised_before"]])
    refill(r)
    assert r.store.stock() == 0 and r.store.find("rejected")


def test_old_copy_cannot_overwrite_newer_work(w):
    s = w.studio.new("horror")
    old = w.store.load(s["id"])
    w.studio.save(s)
    with pytest.raises(Changed):
        w.store.save(old, 5)


def test_quiet_hours_protect_the_live_channel():
    at = lambda h, m: 1_798_502_400 // 86400 * 86400 + h * 3600 + m * 60
    assert studio.quiet(at(23, 30)) and studio.quiet(at(0, 30)) and studio.quiet(at(12, 0)) and not studio.quiet(at(8, 0)) and not studio.quiet(at(20, 0))


# ---------- the owner ----------
def ask(w, action, story_id, note="", key=None):
    w.store.request(key or f"{action}{w.clock()}", story_id, action, note, w.clock())


# ---------- privacy, reports, cleanup ----------


def test_store_needs_its_key_and_says_so(monkeypatch):
    monkeypatch.setenv("STUDIO_D1_ID", "0" * 36)
    for name in ("STUDIO_D1_TOKEN", "CF_API_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(BadConfig):
        connect()


def test_d1_speaks_the_official_rest_format(monkeypatch):
    seen = []
    monkeypatch.setattr(P.net, "post", lambda url, headers, data: seen.append((url, data)) or dict(success=True, result=[dict(results=[], meta=dict(changes=1))]))
    from mystery.studio_store import CloudflareD1
    db = CloudflareD1("a" * 32, "0" * 36, "t")
    assert db.run("SELECT ?", 5) == ([], 1) and seen[0][0].endswith("/d1/database/" + "0" * 36 + "/query") and seen[0][1] == dict(sql="SELECT ?", params=["5"])


def test_error_classes():
    c = P.net.classify
    assert isinstance(c("x", 429), Quota) and c("x", 429, retry_after="7").retry_after == 7
    assert c("x", 429, "Limit 200000 tokens per day (TPD)").daily and isinstance(c("x", 429, '{"code":3040}'), Outage)
    assert isinstance(c("x", 503), Outage) and isinstance(c("x", 401), AuthFailed) and isinstance(c("x", 404), BadConfig) and isinstance(c("x", 400, "json_validate_failed"), Malformed)


def test_studio_has_no_way_to_publish():
    code = "".join((R.HERE / n).read_text(encoding="utf-8") for n in ("studio.py", "studio_flow.py", "studio_store.py", "studio_report.py", "studio_providers.py"))
    assert not re.search(r"graph\.facebook|post_facebook|post_instagram|post_youtube|evening-state|PAGE_TOKEN", code)

