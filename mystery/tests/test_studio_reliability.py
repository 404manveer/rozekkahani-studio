"""Regression tests for the engineering audit of 29 Dec 2026. Each one failed on commit e249e8b (see AUDIT.md)."""
import copy
import json

import pytest

from mystery import studio, studio_answers as answers, studio_flow as flow, studio_policy as policy, studio_providers as P, studio_rules as R
from mystery.story_studio import AuthFailed, BadConfig, Malformed, Outage, Quota
from mystery.studio_store import SQLite, Store
from mystery.tests.studio_fakes import World, draft, issue, review


@pytest.fixture
def w(monkeypatch, tmp_path):
    return World(monkeypatch, tmp_path)


class Dies(BaseException):
    "the machine stops here"


class Cut:
    "a database whose line breaks at the statement that contains `mark`. A group is all or nothing, like the real one"
    def __init__(self, db, mark):
        self.db, self.mark = db, mark

    def run(self, sql, *args):
        if self.mark in sql:
            raise Dies()
        return self.db.run(sql, *args)

    def batch(self, rows):
        if any(self.mark in r[0] for r in rows):
            raise Dies()
        return self.db.batch(rows)


def cut(w, mark, act):
    real, w.store.db = w.store.db, Cut(w.store.db, mark)
    try:
        with pytest.raises(Dies):
            act()
    finally:
        w.store.db = real


def count(w, table, story):
    return w.store.db.run(f"SELECT COUNT(*) AS n FROM {table} WHERE story_id=?", story)[0][0]["n"]


def refill(w, sent=None, **more):
    sent = [] if sent is None else sent
    w.fresh()
    return studio.refill(w.store, w.ai, clock=w.clock, notify=lambda s: sent.append(s["id"]), say=lambda t: sent.append(t), **more)


slipped = lambda s: s["status"] == "ready" and s["revision"] == 0


# ---------- P0-01: a critical point always blocks ----------


# ---------- P0-02: a no stays a no ----------


# ---------- P0-03 and N-1..N-3: the comparison of the episodes ----------
BAD_FAITH = [dict(faithful=True, problems=[dict(part=99, problem="Missing clue")]), dict(faithful=True, problems=[dict(part="2", problem="Missing clue")]), dict(faithful=True, problems=[dict(problem="Missing clue")]),
             dict(faithful=True, problems="part 2 lost the clue"), dict(faithful=True, problems=[dict(part=1, problem="")]), dict(faithful=True), dict(faithful=True, problems=5), dict(faithful=True, problems=[7]), dict(faithful="true", problems=[])]


# ---------- P0-08: every objection is read ----------


# ---------- N-2: strange forms never stop the studio ----------
def test_forms_nobody_expected_are_malformed_not_a_crash():
    base = review(True, 95)
    odd = [None, 5, True, "x", [], [1], {"a": 1}, [[1]], [None], {"id": 5}, ["x", 3]]
    for key in ("approved", "scores", "issues", "checked", "feedback"):
        for value in odd:
            try:
                got = answers.read_review(dict(base, **{key: value}), "कहानी", {"P1"})
                assert got["approved"] is not True                      # P1 was never checked
            except Malformed:
                pass
    for a in odd:
        for b in odd:
            try:
                assert answers.read_faith(dict(faithful=a, problems=b), {1, 2})["faithful"] is not True or b == []
            except Malformed:
                pass


@pytest.mark.parametrize("bad", [{"scenes": [{"start": 1, "opens": 5}]}, {"scenes": [{"start": 1, "answers": 5}]}, {"scenes": [{"start": 1, "opens": [{"text": "x"}]}]}, {"scenes": 4}, {"scenes": [3]}])
def test_strange_scene_analysis_only_pauses(w, bad):
    for p in P.WRITERS:
        w.plan[p, "split"] = lambda user: copy.deepcopy(bad)
    s = w.run()
    assert s["status"] == "paused" and s["stage"] == "split"


# ---------- P0-04: cleanup ----------


# ---------- P0-05: one tap, one action ----------


# ---------- P0-06: confirmation ----------


# ---------- P0-07: nothing finished gets lost ----------


def test_the_workflow_keeps_the_archive_until_the_owner_has_it():
    text = (R.HERE.parent / ".github/workflows/story-studio-run.yml").read_text(encoding="utf-8")
    assert text.index("mystery.studio deliver") < text.index("exit 4") < text.index('rm -f "$STUDIO_DB"')


# ---------- P1-05: groups are all or nothing ----------


def test_d1_group_uses_the_official_batch_form(monkeypatch):
    seen = []
    monkeypatch.setattr(P.net, "post", lambda url, headers, data: seen.append(data) or dict(success=True, result=[dict(success=True, results=[], meta=dict(changes=n)) for n in range(len(data["batch"]))]))
    from mystery.studio_store import CloudflareD1
    db = CloudflareD1("a" * 32, "0" * 36, "t")
    assert [n for _, n in db.batch([("A ?", 1), ("B",)])] == [0, 1] and seen == [dict(batch=[dict(sql="A ?", params=["1"]), dict(sql="B", params=[])])]
    monkeypatch.setattr(P.net, "post", lambda *a: dict(success=True, result=[dict(success=True), dict(success=False)]))
    with pytest.raises(Outage):
        db.batch([("A",), ("B",)])


def test_bot_and_studio_agree_on_the_critical_kinds():
    import re
    js = (R.HERE.parent / "deploy/worker-next.js").read_text(encoding="utf-8")
    assert set(re.findall(r'"([a-z_]+)"', re.search(r'\["safety", "plot_hole"[^\]]*\]', js).group(0))) == set(R.CRITICAL) == {k for k in R.KINDS if policy.is_critical(dict(state="open", severity="minor", kind=k))}


# ====================================================================================================================
# Step 2: limits, bookings, the share of one story, the lock and the honest reserve
# ====================================================================================================================
from datetime import datetime, timezone
import threading

from mystery.studio_store import Changed, usage_day
from mystery.tests.studio_fakes import story

at = lambda *a: datetime(*a, tzinfo=timezone.utc).timestamp()


# ---------- P1-01, N-4: every writer gets a question that fits ----------
def words(count):
    return " ".join(["राजू लालटेन लेकर आँगन पहुँचा, और उसने दरवाज़ा देखा।"] * (count // 8))


def test_a_question_that_can_never_fit_is_not_sent_and_does_not_rest_the_provider(w):
    with pytest.raises(P.TooLong):
        w.ai.ask("groq", "x" * 60000, "y", room=6000)
    assert not w.calls and not w.store.usage("groq", w.clock.now)["calls"] and not w.ai.why_not("groq")


@pytest.mark.parametrize("size", [1000, 1090])
def test_groq_rewrites_a_long_story_by_passages(w, size):
    s = w.studio.new("mystery")
    text = story(0, 0, size // 7)
    s.update(stage="write", concept="c", cast=draft()["cast"], revision=1, drafts=[dict(draft(0, story=text), revision=0, repair=0, writer=dict(provider="gemini", model="g"), code_check=[])],
             issues=[dict(id="P1", kind="logic", severity="major", quote="", quoted=False, problem="who has the key", fix="say it", by="claude", revision=0, state="open", proof="")])
    w.plan["gemini", "write"] = lambda user: Outage("HTTP 503")
    w.plan["groq", "write"] = [dict(passages=[dict([("from", 3), ("to", 4), ("text", "चाबी अब माँ के हाथ में थी।")]), dict([("from", 9), ("to", 9), ("text", "")])], changes=[])]
    w.studio.do_write(s)
    from mystery.studio_episodes import lines_of
    old, new = lines_of(text)[0], lines_of(s["drafts"][-1]["story"])[0]
    assert s["drafts"][-1]["writer"]["provider"] == "groq" and new == old[:2] + ["चाबी अब माँ के हाथ में थी।"] + old[4:8] + old[9:]


@pytest.mark.parametrize("rows", [[], 5, [dict([("from", 5), ("to", 3), ("text", "x")])], [dict([("from", 1), ("to", 999), ("text", "x")])], [dict([("from", 2), ("to", 4), ("text", "x")]), dict([("from", 4), ("to", 5), ("text", "y")])], [dict(a=1)]])
def test_wrong_passages_are_refused(w, rows):
    s = dict(genre="mystery", concept="c", id="x")
    *_, join, _ = w.studio._passages(s, dict(draft(), secret="s"), [], lambda d: d)
    with pytest.raises((Malformed, *flow.BROKEN)):
        join(dict(passages=rows))


# ---------- P1-02: allowances ----------
@pytest.mark.parametrize("tokens_in,tokens_out", [(1000, 6000), (6000, 3000), (3000, 500)])
def test_the_most_expensive_answer_is_booked_before_the_question(w, tokens_in, tokens_out):
    price = P.cost("cloudflare", tokens_in, tokens_out)
    w.ai.budget["cloudflare"]["neurons"] = price - 1
    assert not w.store.reserve("cloudflare", w.clock.now, w.ai.budget["cloudflare"], tokens_in, tokens_out, price)
    w.ai.budget["cloudflare"]["neurons"] = price + 1
    assert w.store.reserve("cloudflare", w.clock.now, w.ai.budget["cloudflare"], tokens_in, tokens_out, price)


def test_afterwards_only_the_real_use_stays(w):
    w.plan["cloudflare"] = [dict(a=1)]
    w.ai.ask("cloudflare", "s", "u", room=4000)
    used = w.store.usage("cloudflare", w.clock.now)
    assert (used["calls"], used["tokens_in"], used["tokens_out"]) == (1, 1000, 800) and abs(used["neurons"] - P.cost("cloudflare", 1000, 800)) < .2


@pytest.mark.parametrize("trouble,kept", [(Outage("connection failed or timed out"), True), (Outage("Cloudflare HTTP 503"), False), (Quota("429", 900), False), (AuthFailed("401"), False), ("not json", None)])
def test_failed_questions_are_counted_carefully(w, trouble, kept):
    w.plan["cloudflare"] = lambda user: trouble
    with pytest.raises((flow.Unavailable, flow.Hold)):
        w.ai.ask("cloudflare", "s", "u", room=2000)
    used = w.store.usage("cloudflare", w.clock.now)
    assert used["calls"] == len(w.calls) and (used["tokens_out"] >= 2000 if kept else used["tokens_out"] == (0 if kept is False else 800 * len(w.calls)))


def test_two_jobs_never_take_the_last_call_together(w):
    won, go = [], threading.Barrier(8)

    def job():
        store = Store(SQLite(w.path))
        go.wait()
        won.append(store.reserve("groq", 5, dict(calls=3), 10, 10, 0))
    rows = [threading.Thread(target=job) for _ in range(8)]
    [t.start() for t in rows], [t.join() for t in rows]
    assert sum(won) == 3 == w.store.usage("groq", 5)["calls"]


@pytest.mark.parametrize("now,reset,name", [((2027, 1, 15, 12), (2027, 1, 16, 8, 5), "2027-01-15"), ((2026, 7, 15, 12), (2026, 7, 16, 7, 5), "2026-07-15"), ((2026, 7, 15, 7, 30), (2026, 7, 16, 7, 5), "2026-07-15"),
                                            ((2026, 7, 15, 6, 30), (2026, 7, 15, 7, 5), "2026-07-14"), ((2027, 3, 13, 12), (2027, 3, 14, 8, 5), "2027-03-13"), ((2027, 3, 14, 12), (2027, 3, 15, 7, 5), "2027-03-14")])
def test_googles_day_follows_summer_and_winter_time(now, reset, name):
    assert P.next_reset("gemini", at(*now)) == at(*reset) and usage_day("gemini", at(*now)) == name


def test_the_other_providers_count_by_utc():
    assert P.next_reset("groq", at(2026, 7, 15, 23, 59)) == at(2026, 7, 16, 0, 5) and usage_day("groq", at(2026, 7, 15, 23, 59)) == "2026-07-15"


# ---------- P1-03: one story cannot use up everything ----------


# ---------- P1-04: the reserve ----------


# ---------- P1-05: the lock ----------
def test_a_job_that_lost_its_lock_asks_nobody_any_more(w):
    real, calls = w.send, []

    def send(self, *a):
        calls.append(a[0])
        if len(calls) == 2:                                             # meanwhile the lock ran out and another job took it
            w.store.db.run("UPDATE leases SET owner='B',until=? WHERE name='studio'", int(w.clock.now + 9999))
        return real(*a)
    w.monkeypatch.setattr(P.Providers, "_send", send)
    with pytest.raises(Changed):
        refill(w)
    assert len(calls) == 2 and not w.store.lease("studio", "C", w.clock.now, 5)


