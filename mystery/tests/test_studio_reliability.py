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
@pytest.mark.parametrize("kind", sorted(R.CRITICAL) + ["Safety", "plot hole", "PLOT_HOLE", "unsafe", "something new"])
@pytest.mark.parametrize("severity", ["minor", "low", None])
def test_no_critical_or_unknown_kind_passes_by_its_severity(w, kind, severity):
    w.plan["claude", "review"] = [review(True, 95, [issue(kind=kind, severity=severity)])]
    assert not slipped(w.run())


def test_a_really_small_remark_still_passes(w):
    w.plan["claude", "review"] = [review(True, 95, [issue(kind="language", severity="minor")])]
    assert slipped(w.run())


@pytest.mark.parametrize("stage", ["split", "release"])
def test_every_later_gate_asks_again(w, stage):
    s = w.run()
    w.store.withdraw_episodes(s["id"])
    s["issues"].append(dict(id="P9", kind="safety", severity="minor", quote="", quoted=False, problem="dangerous", fix="", by="claude", revision=0, state="open", proof=""))
    s.update(status="working", stage=stage)
    w.studio.save(s)
    s = w.studio.advance(s)
    assert s["status"] == "held" and s["hold"] == "policy" and not w.store.stock()


def test_owner_yes_counts_only_for_the_text_he_read(w):
    s = w.run()
    s["issues"].append(dict(id="P9", kind="emotion", severity="major", quote="", quoted=False, problem="flat", fix="", by="claude", revision=0, state="open", proof=""))
    s["owner_ok"], s["owner_ok_draft"] = 5, 0
    w.studio._gate(s)
    s["drafts"].append(s["drafts"][0])
    with pytest.raises(flow.Hold):
        w.studio._gate(s)


# ---------- P0-02: a no stays a no ----------
@pytest.mark.parametrize("trouble", [AuthFailed("401"), BadConfig("404"), Outage("t"), Quota("429", 900), "not json", "{}", {"approved": True}])
def test_rejection_survives_every_error_of_the_second_question(w, trouble):
    w.plan["claude", "review"] = [review(False, 85)] + [trouble] * 6
    s = w.run()
    assert [r["approved"] for r in s["reviews"] if r["provider"] == "claude"][0] is False and s["revision"] >= 1


def test_rejection_survives_a_stopped_job_and_a_busy_reviewer(w):
    w.plan["claude", "review"] = [review(False, 85)]
    s, real = w.studio.new("mystery"), w.send

    def send(self, provider, *more):
        if provider == "claude" and [c for c in w.calls if c[0] == "claude"]:
            raise Dies()
        return real(provider, *more)
    w.monkeypatch.setattr(P.Providers, "_send", send)
    with pytest.raises(Dies):
        w.studio.advance(s)
    w.monkeypatch.setattr(P.Providers, "_send", lambda self, *a: real(*a))
    w.usage = "over"                                                    # Claude may not even be asked any more
    s = w.fresh().resume(w.store.load(s["id"]))
    assert s["reviews"][0]["provider"] == "claude" and s["reviews"][0]["approved"] is False and s["revision"] >= 1


# ---------- P0-03 and N-1..N-3: the comparison of the episodes ----------
BAD_FAITH = [dict(faithful=True, problems=[dict(part=99, problem="Missing clue")]), dict(faithful=True, problems=[dict(part="2", problem="Missing clue")]), dict(faithful=True, problems=[dict(problem="Missing clue")]),
             dict(faithful=True, problems="part 2 lost the clue"), dict(faithful=True, problems=[dict(part=1, problem="")]), dict(faithful=True), dict(faithful=True, problems=5), dict(faithful=True, problems=[7]), dict(faithful="true", problems=[])]


@pytest.mark.parametrize("answer", BAD_FAITH)
def test_wrong_or_contradictory_comparison_never_passes(w, answer):
    for p in P.REVIEWERS:
        w.plan[p, "faith"] = lambda user: copy.deepcopy(answer)
    assert w.run()["status"] in ("held", "paused") and not w.store.stock()


def test_unreadable_comparison_is_asked_once_more(w):
    w.plan["groq", "faith"] = [dict(faithful=True)]
    assert w.run()["status"] == "ready" and w.who("faith") == ["groq", "groq"]


def test_open_repairs_survive_a_pause_and_come_before_the_next_question(w):
    w.plan["groq", "faith"] = [dict(faithful=False, problems=[dict(part=1, problem="the clue is missing"), dict(part=3, problem="wrong name")])]
    asked = []

    def shots(user):
        wish = json.loads(user.split("\nYOUR LAST DRAFT")[0])["correct_this"]
        asked.append(wish)
        return Outage("busy") if "name" in wish and w.clock.now < 1_798_500_000 + 40000 else w.default("shots", user)
    for p in P.WRITERS:
        w.plan[p, "shots"] = shots
    s = w.run()
    assert s["status"] == "paused" and [t["part"] for t in s["faith_open"]] == [3]
    w.clock.now += 13 * 3600
    done = len(asked)
    s = w.fresh().resume(w.store.load(s["id"]))
    assert s["status"] == "ready" and [a for a in asked[done:] if a] == ["wrong name"] and not s["faith_open"]


def test_retry_repairs_the_scenes_instead_of_asking_for_a_better_answer(w):
    w.plan["groq", "faith"] = [dict(faithful=False, problems=[])]
    s = w.run()
    assert s["status"] == "held" and s["hold"] == "faith"
    before = [flow.Studio._spoken(x) for x in s["scripts"]]
    w.studio.owner(dict(action="retry", story_id=s["id"], note=""))
    s = w.studio.advance(w.store.load(s["id"]))
    assert s["status"] == "ready" and all(a != flow.Studio._spoken(x) for a, x in zip(before, s["scripts"]))


def test_a_repair_that_changes_nothing_is_not_a_repair(w):
    w.plan["groq", "faith"] = [dict(faithful=False, problems=[dict(part=1, problem="the clue is missing")])]
    first = []

    def same(user):
        if '"correct_this":""' in user or not first:
            got = w.default("shots", user)
            first.append(got) if '"part":1,' in user else None
            return got
        return copy.deepcopy(first[0])
    w.plan["gemini", "shots"] = same
    assert w.run()["status"] == "held" and not w.store.stock()


# ---------- P0-08: every objection is read ----------
@pytest.mark.parametrize("place", [0, 6, 12, 15, 60])
def test_a_critical_issue_is_seen_at_every_place(w, place):
    rows = [issue(f"small remark number {n} about word choice {n * 7}", severity="minor", kind="language") for n in range(place + 4)]
    rows[place] = issue("dangerous act shown to children", kind="safety", severity="critical")
    w.plan["claude", "review"] = [review(True, 95, rows)]
    assert not slipped(w.run())


@pytest.mark.parametrize("rows", ["The story is unsafe for children", dict(kind="safety", severity="critical", problem="unsafe"), ["unsafe for children"], [dict(kind="safety", quote="x", fix="y")], [dict(kind="safety")]])
def test_objections_in_another_form_are_not_ignored(w, rows):
    w.plan["claude", "review"] = [dict(review(True, 95), issues=rows)]
    s = w.run()
    assert s["revision"] >= 1 and s["reviews"][0]["provider"] == "claude" and s["reviews"][0]["issues"]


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


@pytest.mark.parametrize("bad", [dict(shots=[dict(voices=5)] * 16), dict(shots=[dict(voices=[dict(text=None)], scene=7)] * 16), dict(shots=[]), dict(shots=[dict(voices=[])] * 16, caption=[1])])
def test_strange_shot_script_never_crashes(w, bad):
    w.plan["gemini", "shots"] = lambda user: copy.deepcopy(bad)
    assert w.run()["status"] in ("held", "paused", "ready")


def test_a_surprise_in_one_story_does_not_block_the_others(w):
    w.monkeypatch.setattr(flow.Studio, "do_check", lambda self, s: 1 / 0)
    broken = w.run("horror")
    assert broken["status"] == "held" and broken["hold"] == "error" and "ZeroDivisionError" in broken["reason"]
    w.monkeypatch.undo()
    w2 = World(w.monkeypatch, __import__("pathlib").Path(w.path).parent)
    refill(w2)
    assert w2.store.stock() == 3 and w2.store.load(broken["id"])["status"] == "held"


# ---------- P0-04: cleanup ----------
def test_cleanup_keeps_a_story_that_was_approved_at_the_last_moment(w):
    s, real = w.run(), w.store.db
    real.run("UPDATE stories SET status='paused',updated=1 WHERE id=?", s["id"])

    class Late:
        batch = real.batch

        def run(self, sql, *args):
            out = real.run(sql, *args)
            if sql.startswith("SELECT id FROM stories WHERE status=?") and args[0] == "paused":
                real.run("UPDATE stories SET status='ready',updated=? WHERE id=?", w.clock.now, s["id"])
            return out
    w.store.db = Late()
    w.store.cleanup(w.clock.now, R.RULES["retention_days"], True)
    w.store.db = real
    assert w.store.load(s["id"])["status"] == "ready" and w.store.stock() == 3 and count(w, "reports", s["id"]) == 1


def test_interrupted_cleanup_is_completed_the_next_time(w):
    s = w.run()
    w.store.db.run("UPDATE stories SET status='cleaned',data='{}' WHERE id=?", s["id"])       # as the old version could leave it
    w.store.cleanup(w.clock.now, R.RULES["retention_days"], True)
    assert not count(w, "episodes", s["id"]) and not count(w, "reports", s["id"])


# ---------- P0-05: one tap, one action ----------
@pytest.mark.parametrize("action", ["reject", "regenerate"])
def test_interrupted_decision_is_carried_out_exactly_once(w, action):
    s = w.run()
    key = f"{s['id']}:{action}:{s['version']}"
    w.store.request(key, s["id"], action, "scarier", 1)
    for mark in ("UPDATE requests SET done=1", "UPDATE OR IGNORE stories"):                  # stops at different places
        cut(w, mark, lambda: w.studio.owner(w.store.requests()[0]))
        x = w.store.load(s["id"])
        assert x["status"] == "ready" and x["version"] == s["version"] and w.store.stock() == 3 and len(w.store.requests()) == 1       # nothing half done
    w.studio.owner(w.store.requests()[0])
    assert not w.store.requests() and not w.store.stock() and len(w.store.find("working")) == 1
    assert w.store.load(s["id"])["extra"] == (action == "reject")
    row = dict(id=key, action=action, story_id=s["id"], note="scarier")
    assert "changed since" in w.studio.owner(row) and len(w.store.find("working")) == 1


def test_a_decision_about_an_older_version_is_not_applied(w):
    s = w.run()
    w.store.request(f"{s['id']}:reject:{s['version']}", s["id"], "reject", "old wish", 1)
    x, sent = w.store.load(s["id"]), []
    w.studio.save(x)
    refill(w, sent, new=0)
    assert w.store.load(s["id"])["extra"] == 0 and any("changed since" in t for t in sent)


def test_one_strange_request_does_not_block_the_next(w):
    s, sent = w.run(), []
    w.store.request("a", s["id"], "posted", "abc", 1)
    w.store.request("b", s["id"], "dance", "", 2)
    w.store.request("c", "nobody", "reject", "", 3)
    w.monkeypatch.setattr(w.store.__class__, "episode", lambda *a: 1 / 0)
    refill(w, sent, new=0)
    assert not w.store.requests() and sum("📖" in t for t in sent) == 3


# ---------- P0-06: confirmation ----------
def test_interrupted_confirmation_is_completed_by_the_same_job(w):
    s = w.run()
    for n in (1, 2):
        w.store.take(f"t{n}", 5), w.store.confirm(s["id"], n, f"t{n}", 6)
    w.store.take("t3", 7)
    cut(w, "SET status='published',updated", lambda: w.store.confirm(s["id"], 3, "t3", 8))
    assert w.store.confirm(s["id"], 3, "t3", 9) and w.store.confirm(s["id"], 3, "t3", 9) and w.store.load(s["id"])["status"] == "published"
    w.store.db.run("UPDATE stories SET status='ready' WHERE id=?", s["id"])                  # as the old version could leave it
    assert w.store.confirm(s["id"], 3, "t3", 9) and w.store.load(s["id"])["status"] == "published"


@pytest.mark.parametrize("part,token", [(1, "other"), (2, "t"), (1, ""), (9, "t")])
def test_nobody_else_can_confirm(w, part, token):
    s = w.run()
    w.store.take("t", 5)
    assert not w.store.confirm(s["id"], part, token, 6) and w.store.load(s["id"])["status"] == "ready"


# ---------- P0-07: nothing finished gets lost ----------
def test_a_failed_message_waits_and_is_sent_later_only_once(w):
    sent, works = [], [False]
    notify = lambda s: works[0] and not sent.append(s["id"])
    say = lambda t: works[0] and not sent.append(t)
    go = lambda new: studio.refill(w.store, w.ai, new=new, clock=w.clock, notify=notify, say=say)
    go(1)
    assert w.store.stock() == 3 and not sent and studio.deliver(w.store, 5, notify, say) == 1
    works[0] = True
    go(0), go(0)
    assert sent == [w.store.find("ready")[0]["id"]]


def test_a_story_that_finished_just_before_a_crash_is_reported(w):
    s, sent = w.run(), []                                               # finished, but nobody was told
    refill(w, sent, new=0)
    assert sent == [s["id"]]


@pytest.mark.parametrize("fails", ["sendMessage", "sendDocument"])
def test_tell_reports_failure(w, monkeypatch, fails):
    s = w.run()
    monkeypatch.setattr(studio, "telegram", lambda method, *a: method != fails)
    assert studio.tell(s) is False
    monkeypatch.setattr(studio, "telegram", lambda *a: True)
    assert studio.tell(s) is True


def test_the_workflow_keeps_the_archive_until_the_owner_has_it():
    text = (R.HERE.parent / ".github/workflows/story-studio-run.yml").read_text(encoding="utf-8")
    assert text.index("mystery.studio deliver") < text.index("exit 4") < text.index('rm -f "$STUDIO_DB"')


# ---------- P1-05: groups are all or nothing ----------
def test_a_broken_group_changes_nothing(w):
    s = w.run()
    with pytest.raises(Exception):
        w.store.db.batch([("DELETE FROM episodes",), ("UPDATE stories SET nonsense=1",)])
    assert w.store.stock() == 3 and w.store.save(s, 5) is None


def test_decision_about_a_story_that_is_already_out(w):
    s = w.run()
    w.store.take("t", 5)
    before = w.store.load(s["id"])
    assert "Too late" in w.studio.owner(dict(action="regenerate", story_id=s["id"], note="")) and w.store.load(s["id"]) == before and not w.store.find("working")


def test_old_database_gets_the_new_tables_and_keeps_its_stories(w, tmp_path):
    db = SQLite(tmp_path / "old.db")
    from mystery.studio_store import MIGRATIONS, statements
    for sql in statements(MIGRATIONS[0][1]):
        db.run(sql)
    s = w.run()
    old = {k: v for k, v in s.items() if k not in ("refusals", "faith_open", "version")}
    db.run("INSERT INTO stories (id,genre,status,stage,idea_key,created,updated,data) VALUES ('old','horror','working','faith','k',1,1,?)", json.dumps(dict(old, id="old"), ensure_ascii=False))
    w.path = str(tmp_path / "old.db")
    st = w.fresh()
    assert {r["version"] for r in w.store.db.run("SELECT version FROM studio_migrations")[0]} == {m[0] for m in MIGRATIONS}
    assert st.advance(w.store.load("old"))["status"] == "ready"
    Store(SQLite(w.path))                                               # a second start changes nothing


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
from mystery.tests.studio_fakes import PART, story

at = lambda *a: datetime(*a, tzinfo=timezone.utc).timestamp()


# ---------- P1-01, N-4: every writer gets a question that fits ----------
def words(count):
    return " ".join(["राजू लालटेन लेकर आँगन पहुँचा, और उसने दरवाज़ा देखा।"] * (count // 8))


@pytest.mark.parametrize("size", [110, 165, 205, 235])
@pytest.mark.parametrize("genre", ["horror", "interactive"])
def test_a_shot_script_fits_groq_at_every_length(w, size, genre):
    for p in ("gemini", "cloudflare"):
        w.plan[p, "shots"] = Outage("503")
        w.plan[p, "shots"] = lambda user: Outage("HTTP 503")
    part = dict(part=2, title="शीर्षक", text=words(size), hook="चाबी किसके पास थी?", reveal="र" * 150, contrast="क" * 120, urgency="उ" * 120, proof="प" * 120, cliffhanger="स" * 120, question="क्या?", payoff="")
    s = w.studio.new(genre)
    s.update(cast=PART[1]["cast"], secret="x " * 200, title="नाम", parts=[dict(part, part=1, reveal="चाबी दोस्त के पास थी"), part, dict(part, part=3, reveal="माँ ने संदूक बदला")])
    got = w.studio.write_shots(s, part)
    question = [c for c in w.calls if c[0] == "groq"][0]
    assert got["writer"]["provider"] == "groq" and P.tokens(question[2] + question[3]) + 3300 <= P.MINUTE_TOKENS["groq"]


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


def test_only_the_broken_shots_are_repaired(w):
    broken = []

    def shots(user):
        got = w.default("shots", user)
        if '"task":"repair"' not in user and not broken:
            got["shots"][3]["camera"] = dict(view="moon", move="push")
            broken.append(got)
        return got
    w.plan["gemini", "shots"] = shots
    s = w.run()
    asked = [json.loads(c[3]) for c in w.calls if c[1] == "shots" and '"task":"repair"' in c[3]]
    assert s["status"] == "ready" and [x["n"] for x in asked[0]["repair_these"]] == [4] and s["scripts"][0]["tries"] == 2


@pytest.mark.parametrize("rule,text,whole", [("SCENE-003", "99 spoken words in total; use 115", True), ("SCENE-002", "9 shots; use 15 to 20", True), ("SCENE-008", "shots 3 to 6 all use the same camera view; vary them", False), ("SAFE-001", "remove 'x'", True),
                                             ("RETENTION-001", "'urgency' is missing", False), ("SCARE-001", 'the cliffhanger shot needs "scare": true', False), ("SCENE-005", "too little movement: at least 40%", True)])
def test_which_mistakes_need_the_whole_script(rule, text, whole):
    assert (flow.Studio._few_shots(copy.deepcopy(PART[1]), [(rule, text)], lambda x: x) is None) is whole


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
@pytest.mark.parametrize("name,most", [("calls", 5), ("tokens", 20000), ("neurons", 50)])
def test_a_story_stops_at_its_share_and_can_get_more(w, name, most):
    w.monkeypatch.setitem(R.RULES["story_budget"], name, most)
    s = w.run()
    assert s["status"] == "held" and s["hold"] == "budget" and "/storyretry" in s["reason"] and s["spent"][name] <= most
    drafts = len(s["drafts"])
    w.monkeypatch.setitem(R.RULES["story_budget"], name, most * 20)
    assert "Continuing" in w.studio.owner(dict(action="retry", story_id=s["id"], note=""))
    s = w.fresh().resume(w.store.load(s["id"]))
    assert s["status"] == "ready" and s["more_budget"] == 1 and len(s["drafts"]) == max(1, drafts)      # nothing is written twice


def test_the_share_never_makes_a_check_weaker(w):
    w.monkeypatch.setitem(R.RULES["story_budget"], "claude", 1)
    w.plan["claude", "review"] = [review(False, 60, [issue()])]
    s = w.run()
    assert s["spent"]["claude"] == 1 and [r["provider"] for r in s["reviews"]][-1] == "groq" and s["status"] == "ready"


def test_a_usual_story_stays_far_below_its_share(w):
    s = w.run()
    assert 0 < s["spent"]["calls"] < R.RULES["story_budget"]["calls"] / 3 and s["spent"]["tokens"] == 1800 * s["spent"]["calls"]


# ---------- P1-04: the reserve ----------
def test_blocked_evenings_are_not_called_stock(w):
    s = w.run()
    assert w.store.coverage() == dict(prepared=3, evenings=3, blocked=0, publishing=0, unclear=0, stories=1, next=True)
    w.store.take("t", 5)
    assert w.store.coverage() == dict(prepared=2, evenings=2, blocked=0, publishing=1, unclear=0, stories=1, next=False)
    w.store.stale(10 ** 12, 1)
    assert w.store.coverage() == dict(prepared=2, evenings=0, blocked=2, publishing=0, unclear=1, stories=1, next=False) and w.store.stock() == 0
    assert "blocked" in studio.health(w.store, w.clock.now).splitlines()[0] and w.store.take("u", 6) is None
    w.store.give_back(s["id"], 1, "t", 7)
    assert w.store.stock() == 3


def test_a_blocked_reserve_is_not_filled_for_ever(w):
    for _ in range(3):
        w.run(flow.sequence(w.store))
    w.store.take("t", 5), w.store.stale(10 ** 12, 1)
    calls = len(w.calls)
    refill(w, new=2)
    assert len(w.calls) == calls                                        # 8 are finished; more would only wait behind the same question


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


def test_the_lock_is_renewed_while_the_job_works(w):
    w.monkeypatch.setattr(studio, "LEASE", 30)                          # shorter than the job
    refill(w)
    assert w.store.stock() == 3 and w.store.lease("studio", "next", w.clock.now, 5)
