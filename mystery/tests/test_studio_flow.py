import json
import re
import threading

import pytest

from mystery import studio, studio_flow as flow, studio_providers as P, studio_report as report, studio_rules as R
from mystery.story_studio import AuthFailed, BadConfig, Hold, Malformed, Outage, Quota, Refusal
from mystery.studio_store import Changed, SQLite, Store, connect, scrub
from mystery.tests.studio_fakes import PART, World, draft, issue, review, story

N = 3                                  # the pretend story of the fakes needs three episodes


@pytest.fixture
def w(monkeypatch, tmp_path):
    return World(monkeypatch, tmp_path)


def always(x):
    return lambda user: x


# ---------- the good path ----------
def test_complete_story_with_all_three_first_reviews(w):
    s = w.run()
    assert s["status"] == "ready" and w.store.stock() == N
    assert w.who("review") == ["claude", "groq", "cloudflare"] and w.who("write") == ["gemini"]
    assert s["drafts"][0]["writer"]["model"] == "gemini-3.5-flash" and "".join(p["text"] for p in s["parts"]) == s["drafts"][-1]["story"]


def test_reviewers_do_not_see_each_other_in_the_first_round(w):
    w.plan["claude", "review"] = [review(False, 60, [issue("SECRET-OPINION about the lamp")])]
    w.run()
    first = [c for c in w.calls if c[1] == "review"][:3]
    assert not any("SECRET-OPINION" in c[2] + c[3] for c in first)


# ---------- writers failing ----------
@pytest.mark.parametrize("trouble", [Outage("503"), Outage("connection failed or timed out"), Quota("429"), "not json {", {"story": "छोटा"}])
def test_gemini_trouble_moves_to_groq(w, trouble):
    w.plan["gemini", "write"] = always(trouble)
    s = w.run()
    assert s["status"] == "ready" and s["drafts"][0]["writer"]["provider"] == "groq"
    assert w.who("review") == ["claude", "cloudflare"]                  # Groq never judges its own text
    assert any(f["provider"].startswith("gemini") for f in s["fallbacks"])
    assert len([c for c in w.calls if c[0] == "gemini" and c[1] == "write"]) <= 3 * 3 * 2


def test_groq_down_too_cloudflare_writes(w):
    w.plan.update({("gemini", "write"): always(Outage("503")), ("groq", "write"): always(Quota("429", daily=True))})
    s = w.run()
    assert s["drafts"][0]["writer"]["provider"] == "cloudflare" and "cloudflare" not in w.who("review")


def test_everything_down_pauses_and_continues_later_without_losing_work(w):
    w.plan["claude", "review"] = [review(False, 70, [issue()])]
    gone = {(p, "write"): always(Outage("503")) for p in P.WRITERS}
    first = w.studio.new("horror")
    real = w.default

    def after_first(stage, user):
        if stage == "review":
            w.plan.update(gone)
        return real(stage, user)
    w.default = after_first
    s = w.studio.advance(first)
    assert s["status"] == "paused" and s["stage"] == "write" and s["revision"] == 1 and len(s["drafts"]) == 1 and len(s["reviews"]) == 3
    w.default = real
    for key in gone:
        del w.plan[key]
    calls = len(w.calls)
    w.clock.now += 3 * 3600
    again = w.fresh().resume(w.store.load(s["id"]))
    assert again["status"] == "ready" and len([c for c in w.calls[calls:] if c[1] == "write"]) == 1
    assert again["drafts"][0]["story"] == s["drafts"][0]["story"] and again["issues"][0]["state"] == "resolved"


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
def test_rewrite_by_groq_removes_groq_from_the_judges(w):
    w.plan["cloudflare", "review"] = [review(False, 70, [issue()])]
    w.plan["claude", "review"] = [review(), Outage("timeout"), Outage("timeout"), Outage("timeout")]
    n = []
    w.plan["gemini", "write"] = lambda user: n.append(1) or (draft(0) if len(n) == 1 else Outage("503"))
    s = w.run()
    assert [d["writer"]["provider"] for d in s["drafts"]] == ["gemini", "groq"]
    assert [r["provider"] for r in s["reviews"] if r["revision"] == 1] == ["cloudflare"]
    assert s["status"] == "ready" and {x["writer"]["provider"] for x in s["scripts"]} == {"groq"}      # Gemini rests, and Groq gets the short form of the scenes
    assert w.who("faith") == ["cloudflare"]                             # Groq wrote both, so it may not compare them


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
@pytest.mark.parametrize("usage", ["over", "stale", "missing"])
def test_claude_is_skipped_without_a_good_reading(w, usage):
    w.usage = usage
    s = w.run()
    assert s["status"] == "ready" and "claude" not in [c[0] for c in w.calls]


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
def test_rejection_then_final_lead_checks_every_point(w):
    w.plan["claude", "review"] = [review(False, 70, [issue("The mother has no reason to hide the key at night", "motivation")])]
    w.plan["groq", "review"] = [review(False, 72, [issue()])]
    s = w.run()
    assert s["status"] == "ready" and s["revision"] == 1 and [i["state"] for i in s["issues"]] == ["resolved"] * 2
    assert [r["provider"] for r in s["reviews"]] == ["claude", "groq", "cloudflare", "claude"]     # only one more review is spent


def test_approval_without_checking_the_old_points_is_invalid(w):
    w.plan["groq", "review"] = [review(False, 72, [issue()])]
    w.plan["claude", "review"] = [review(), review(), review()]          # says yes, but ignores the open point twice
    s = w.run()
    assert s["status"] == "ready" and s["reviews"][-1]["provider"] == "groq"


def test_still_broken_beats_solved_and_revisions_end(w):
    bad = issue()
    w.plan["groq", "review"] = [review(False, 70, [bad])]
    w.plan["claude", "review"] = lambda user: review(False, 80, checked=[(i["id"], False) for i in json.loads(user)["raised_before"]], issues=[] if "P1" in user else [bad])
    s = w.run()
    assert s["status"] == "rejected" and s["revision"] == 3 and len(s["drafts"]) == 4 and not w.store.stock()
    assert len([r for r in s["reviews"] if r["revision"]]) == 3 and "revision limit" in s["reason"]


@pytest.mark.parametrize("kind", sorted(R.CRITICAL))
def test_critical_problem_beats_a_high_score(w, kind):
    w.plan["cloudflare", "review"] = [review(True, 99, [issue(kind=kind, severity="critical")])]
    assert w.run()["revision"] == 1


def test_low_score_is_not_approved_and_says_what_is_weak(w):
    for p in P.REVIEWERS:
        w.plan[p, "review"] = [review(True, 80)]
    s = w.run()
    assert s["revision"] == 1 and "points" in s["issues"][0]["problem"]
    w.monkeypatch.setenv("STUDIO_THRESHOLD", "75")
    for p in P.REVIEWERS:
        w.plan[p, "review"] = [review(True, 80)]
    assert w.run()["revision"] == 0


def test_conflicting_wishes_have_a_fixed_order(w):
    w.plan["claude", "review"] = [review(False, 70, [issue("Make the ending slower and sadder for the family", "ending")])]
    w.plan["groq", "review"] = [review(False, 70, [issue("Make the ending faster, the clock evidence is wrong", "logic")])]
    w.plan["cloudflare", "review"] = [review(False, 70, [issue("This scene shows a dangerous act to children", "safety")])]
    w.run()
    asked = json.loads([c for c in w.calls if c[1] == "write"][1][3])
    assert ["dangerous" in asked["open_points"][0]["problem"], "faster" in asked["open_points"][1]["problem"], "slower" in asked["open_points"][2]["problem"]] == [True] * 3
    assert "follow the earlier one" in asked["task"]


@pytest.mark.parametrize("answer", ["yes, great story!", {"approved": "true"}, {"approved": True}, {"approved": True, "scores": {k: 999 for k in R.WEIGHTS}}])
def test_invalid_review_is_never_a_yes(w, answer):
    for p in P.REVIEWERS:
        w.plan[p, "review"] = always(answer)
    s = w.run()
    assert s["status"] == "paused" and not s["reviews"] and not w.store.stock()


def test_a_no_in_bad_form_still_counts_as_no(w):
    w.plan["claude", "review"] = [dict(approved=False, feedback="The ending is not supported")]
    s = w.run()
    assert s["reviews"][0]["approved"] is False and s["revision"] == 1


@pytest.mark.parametrize("second", [review(True, 95), "broken", Outage("503")])
def test_a_no_without_reason_cannot_become_a_yes_when_asked_again(w, second):
    first = review(False, 85)
    w.plan["claude", "review"] = [first] + ([second] if not isinstance(second, Exception) else [second] * 3)
    s = w.run()
    assert s["reviews"][0]["provider"] == "claude" and s["reviews"][0]["approved"] is False and s["revision"] >= 1


def test_a_no_is_not_replaced_by_asking_somebody_else(w):
    no = lambda user: review(False, 60, [] if "P1" in user else [issue()], [(i["id"], False) for i in json.loads(user)["raised_before"]])
    w.plan["claude", "review"] = no
    s = w.run()
    assert [r["provider"] for r in s["reviews"] if r["revision"]] == ["claude"] * 3 and s["status"] == "rejected"


def test_pause_between_two_reviews_does_not_repeat_the_first(w):
    s = w.studio.new("horror")
    real, seen = w.studio.save, []

    def crash(x):
        real(x)
        if len(x["reviews"]) == 1 and not seen:
            seen.append(1)
            raise KeyboardInterrupt
    w.studio.save = crash
    with pytest.raises(KeyboardInterrupt):                              # the machine dies
        w.studio.advance(s)
    s = w.fresh().resume(w.store.load(s["id"]))
    assert s["status"] == "ready" and w.who("review") == ["claude", "groq", "cloudflare"] and w.who("write") == ["gemini"]


def test_shot_scripts_are_not_written_twice_after_an_outage(w):
    n, real = [], w.default
    def shots(user):
        n.append(1)
        return Outage("503") if 3 <= len(n) <= 12 else real("shots", user)
    w.plan["gemini", "shots"] = shots
    w.plan["cloudflare", "shots"] = always(Outage("503"))
    w.plan["groq", "shots"] = always(Outage("503"))
    s = w.run()
    assert s["status"] == "paused" and [x["part"] for x in s["scripts"]] == [1, 2] and w.store.stock() == 0
    w.clock.now += 86400
    n[:] = [1] * 20
    s = w.fresh().resume(w.store.load(s["id"]))
    assert s["status"] == "ready" and [x["part"] for x in s["scripts"]] == [1, 2, 3]


def test_unfaithful_episode_is_written_again(w):
    w.plan["groq", "faith"] = [dict(faithful=False, problems=[dict(part=2, problem="the key is missing", fix="show it")])]
    s = w.run()
    assert s["status"] == "ready" and len(w.who("shots")) == N + 1 and "the key is missing" in [c for c in w.calls if c[1] == "shots"][-1][3]


def test_whole_story_is_approved_before_any_split(w):
    w.plan["claude", "review"] = [review(False, 60, [issue()])]
    w.run()
    order = [c[1] for c in w.calls]
    assert order.index("split") > max(i for i, x in enumerate(order) if x == "review")


# ---------- code checks ----------
def test_code_checks_come_before_any_review_and_are_limited(w):
    n = []
    w.plan["gemini", "write"] = lambda user: n.append(1) or draft(1, story=story(1, len(n)).replace("राजू", "खून"))
    s = w.run()
    assert s["status"] == "rejected" and not w.who("review") and len(w.who("write")) == 6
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
def test_rotation_moves_only_after_a_finished_story(w):
    order = []
    for _ in range(6):
        g = flow.sequence(w.store)
        order.append(g)
        assert w.run(g)["status"] == "ready"
        assert flow.sequence(w.store) != g
    assert order == ["horror", "mystery", "suspense", "psychological", "interactive", "horror"]
    w.plan["gemini", "write"] = [dict(refusal="no")]
    w.run("mystery")
    assert flow.sequence(w.store) == "mystery"                          # a failed story does not use up its turn


def test_interactive_story_asks_in_every_episode(w):
    s = w.run("interactive")
    assert s["status"] == "ready" and all("?" in p["question"] for p in s["parts"])
    parts = [dict(p, question="") for p in s["parts"]]
    assert any("needs a question" in m for m in R.check_parts(s["drafts"][-1]["story"], parts, "interactive")) and not R.check_parts(s["drafts"][-1]["story"], parts, "horror")
    prompt = [c for c in w.calls if c[1] == "split"][0][2]
    assert "one Hindi question that lets viewers" in prompt and "Never say that comments decide" in prompt


def test_story_too_close_to_an_old_one_is_refused(w):
    a = w.run()
    w.tag = 0                                                           # the writer returns the same idea again, then a new one
    b = w.run("horror")
    assert b["status"] == "ready" and b["concept"] != a["concept"] and b["notes"]


# ---------- reserve ----------
def refill(w, **more):
    w.fresh()
    return studio.refill(w.store, w.ai, clock=w.clock, notify=lambda s: None, say=lambda t: w.said.append(t), **more)


@pytest.fixture
def r(w):
    w.said = []
    return w


def test_reserve_fills_to_seven_evenings_and_stops(r):
    refill(r)
    assert r.store.stock() == N
    refill(r, new=2)
    assert r.store.stock() == 9                                         # 6 were not enough for 7 evenings, so a third story was written
    calls = len(r.calls)
    refill(r, new=2)
    assert len(r.calls) == calls and [(q["seq"], q["part"]) for q in r.store.queue()] == [(a, b) for a in (1, 2, 3) for b in (1, 2, 3)]


def test_unfinished_and_rejected_stories_never_count(r):
    r.plan["claude", "review"] = lambda user: review(False, 50, [issue(kind="plot_hole", severity="critical")], [(i["id"], False) for i in json.loads(user)["raised_before"]])
    refill(r)
    assert r.store.stock() == 0 and r.store.find("rejected")


def test_reserve_keeps_serving_while_every_provider_is_down(r):
    refill(r), refill(r)
    r.plan.update({p: always(Outage("503")) for p in ("gemini", "groq", "claude", "cloudflare")})
    for n in range(2 * N):
        got = r.store.take(f"job{n}", r.clock())
        assert got and r.store.confirm(got["story_id"], got["part"], f"job{n}", r.clock())
        refill(r)
    assert r.store.take("x", r.clock()) is None and len(r.store.find("published")) == 2


def test_two_jobs_never_generate_at_the_same_time(r):
    assert r.store.lease("studio", "other", r.clock(), 600)
    refill(r)
    assert not r.calls
    r.clock.now += 700                                                  # the other job died
    refill(r)
    assert r.store.stock() == N


def test_only_one_job_can_take_an_episode(r):
    refill(r)
    won, go = [], threading.Barrier(8)

    def job(n):
        store = Store(SQLite(r.path))
        go.wait()
        try:
            got = store.take(f"job{n}", 100)
        except Exception:
            got = None
        if got:
            won.append(got["part"])
    rows = [threading.Thread(target=job, args=(n,)) for n in range(8)]
    [t.start() for t in rows], [t.join() for t in rows]
    assert won == [1] and r.store.stock() == N - 1


def test_failed_publication_is_never_called_published_and_never_doubled(r):
    refill(r)
    got = r.store.take("job1", r.clock())
    assert r.store.take("job2", r.clock()) is None                      # part 2 waits for part 1
    assert not r.store.confirm(got["story_id"], 1, "somebody else", r.clock())
    r.clock.now += 7 * 3600                                             # the job died: nobody knows
    refill(r)
    assert any("really posted" in t for t in r.said) and r.store.take("job3", r.clock()) is None
    attempt = r.store.episode(got["story_id"], 1)["attempt_id"]
    r.store.request(f"{got['story_id']}:out:1:{attempt}", got["story_id"], "notposted", "1", r.clock())
    refill(r)
    again = r.store.take("job4", r.clock())
    assert again["part"] == 1 and r.store.confirm(again["story_id"], 1, "job4", r.clock()) and not r.store.confirm(again["story_id"], 1, "job5", r.clock())


def test_old_copy_cannot_overwrite_newer_work(w):
    s = w.studio.new("horror")
    old = w.store.load(s["id"])
    w.studio.save(s)
    with pytest.raises(Changed):
        w.store.save(old, 5)


def test_same_words_cannot_enter_two_stories(w):
    s = w.run()
    assert not w.store.put_episode("other", 1, "t", s["scripts"][0]["script"], 5)


def test_quiet_hours_protect_the_live_channel():
    at = lambda h, m: 1_798_502_400 // 86400 * 86400 + h * 3600 + m * 60
    assert studio.quiet(at(23, 30)) and studio.quiet(at(0, 30)) and studio.quiet(at(12, 0)) and not studio.quiet(at(8, 0)) and not studio.quiet(at(20, 0))


# ---------- the owner ----------
def ask(w, action, story_id, note="", key=None):
    w.store.request(key or f"{action}{w.clock()}", story_id, action, note, w.clock())


def test_owner_can_approve_a_rejected_story_but_not_a_critical_one(r):
    weak = lambda user: review(False, 80, [] if "P1" in user else [issue(kind="emotion")], [(i["id"], False) for i in json.loads(user)["raised_before"]])
    r.plan["claude", "review"] = weak
    s = r.run()
    assert s["status"] == "rejected"
    ask(r, "approve", s["id"])
    refill(r, new=0)
    assert r.store.load(s["id"])["status"] == "ready" and r.store.stock() == N
    r.plan["claude", "review"] = lambda user: review(False, 80, [issue(kind="plot_hole", severity="critical")], [(i["id"], False) for i in json.loads(user)["raised_before"]])
    s = r.run("horror")
    ask(r, "approve", s["id"])
    refill(r, new=0)
    assert r.store.load(s["id"])["status"] == "rejected" and "cannot skip" in r.said[-1]


def test_owner_reject_sends_a_ready_story_back(r):
    refill(r)
    s = r.store.find("ready")[0]
    ask(r, "reject", s["id"], "ending must be scarier", key="same")
    ask(r, "reject", s["id"], "ending must be scarier", key="same")      # tapped twice
    refill(r, new=0)
    s = r.store.load(s["id"])
    assert s["status"] == "ready" and s["extra"] == 1 and any("scarier" in i["problem"] for i in s["issues"]) and r.store.stock() == N


def test_owner_regenerate_replaces_the_idea(r):
    refill(r)
    s = r.store.find("ready")[0]
    ask(r, "regenerate", s["id"])
    refill(r, new=0)
    assert r.store.load(s["id"])["status"] == "withdrawn" and r.store.stock() == N and r.store.find("ready")[0]["genre"] == s["genre"]


def test_owner_cannot_change_what_is_already_out(r):
    refill(r)
    got = r.store.take("j", r.clock())
    r.store.confirm(got["story_id"], 1, "j", r.clock())
    ask(r, "regenerate", got["story_id"])
    refill(r, new=0)
    assert "Too late" in r.said[-1] and r.store.stock() == N - 1


# ---------- privacy, reports, cleanup ----------
def test_keys_never_reach_the_archive_or_the_report(w):
    key = "gsk_" + "A1b2" * 12
    w.plan["claude", "review"] = [review(False, 70, [issue(f"strange text {key} inside")])]
    s = w.run()
    raw = open(w.path, "rb").read().decode("utf-8", "replace")
    assert key not in raw and key not in report.markdown(s) and key not in json.dumps(report.structured(s)) and key not in report.summary(s)


def test_logs_hold_no_story_text(w, capsys):
    w.studio.log = w.ai.log = print
    w.plan["claude", "review"] = [review(False, 70, [issue("The lamp is a private detail")])]
    s = w.run()
    out = capsys.readouterr().out
    assert out and not re.search("[\u0900-\u097f]", out) and "private detail" not in out and s["concept"] not in out


def test_report_shows_versions_scores_and_solutions(w):
    w.plan["groq", "review"] = [review(False, 72, [issue()])]
    s = w.run()
    text = report.markdown(s)
    for part in ("## Scores", "✅ solved", "What changed between the versions", "Draft 1 → draft 2", "## Episodes", "editorial estimates", "gemini-3.5-flash"):
        assert part in text
    assert s["drafts"][0]["story"] in text and s["drafts"][1]["story"] in text and "Groq: 72/100 (for revision 0)" in report.summary(s)
    d = report.structured(s)
    assert d["comparisons"][0]["added"] and len(d["drafts"]) == 2 and d["fallbacks"] == s["fallbacks"]


def test_cleanup_only_removes_old_finished_material(w):
    s = w.run()
    w.plan["gemini", "write"] = [dict(refusal="no")]
    held = w.run("horror")
    days = R.RULES["retention_days"]
    later = w.clock.now + 400 * 86400
    w.store.cleanup(later, days, True)
    assert w.store.load(s["id"])["drafts"] and w.store.load(held["id"])["notes"] == [] and w.store.stock() == N
    for n in range(N):
        got = w.store.take(f"t{n}", w.clock())
        w.store.confirm(got["story_id"], got["part"], f"t{n}", w.clock())
    assert w.store.cleanup(later, days)["published"] == 1 and w.store.load(s["id"])["status"] == "published"
    w.store.cleanup(later, days, True)
    assert w.store.load(s["id"])["status"] == "cleaned" and any(i["concept"] == s["concept"] for i in w.store.ideas())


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
