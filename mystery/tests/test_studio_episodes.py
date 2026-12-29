"""The finished story decides the number of episodes (owner, 29 Dec 2026)."""
import copy
import json

import pytest

import episode as live_queue
from check import problems
from mystery import studio, studio_episodes as E, studio_flow as flow, studio_report as report, studio_rules as R
from mystery.story_studio import Outage
from mystery.tests.studio_fakes import PART, REVEALS, World, analysis, draft, issue, review

W = "राजू लालटेन लेकर आँगन पहुँचा और उसने दरवाज़ा देखा जहाँ चाबी अब भी लटकी थी".split()


def scene(n, size=60, **more):
    "one pretend scene of `size` words: short sentences, all different"
    text, left = "", size
    while left > 0:
        k = min(12, left)
        text += " ".join([f"दृश्य{n}", f"पल{left}"][:k] + W[:max(0, k - 2)]) + "। "
        left -= k
    return dict(dict(text=text, reveal=REVEALS[n], contrast="उल्टा निकला", urgency="सुबह तक", proof="लालटेन", proof_words="लालटेन", pull=3, emotion=["fear", "hope"][n % 2]), **more)


def build(*rows):
    "-> (story, what the analyst says). Each scene opens a question that a later one answers"
    story, out, line = "", [], 1
    for i, r in enumerate(rows):
        last = i == len(rows) - 1
        out.append({**dict(start=line, title=f"दृश्य {i}", ask="", opens=[] if last else [dict(id=f"Q{i + 1}", text=f"सवाल {i + 1}?")], answers=[f"Q{n}" for n in range(1, i + 1)] if last else [f"Q{i}"] if i > 1 else []), **{k: v for k, v in r.items() if k != "text"}})
        line += len(E.lines_of(r["text"])[0])
        story += r["text"]
    if len(out) == 1:                                                    # a complete short story opens and answers its question in one scene
        out[0].update(opens=[dict(id="Q1", text="सवाल 1?")], answers=["Q1"])
    return story, dict(central=dict(question="Q1", clues=[" ".join(rows[0]["text"].split()[:3])]), scenes=out)


def plan(*rows, genre="mystery", change=None):
    story, data = build(*rows)
    if change:
        change(data["scenes"])
    return (story,) + E.plan("x", genre, story, data, "कहानी")


@pytest.mark.parametrize("sizes,count", [([130], 1), ([60, 60, 60], 1), ([100, 100, 100], 2), ([70] * 6, 3), ([95] * 8, 4), ([90] * 10, 5), ([100] * 12, 6), ([190] * 7, 7)])
def test_the_content_decides_the_number(sizes, count):
    story, p, parts = plan(*(scene(i, n) for i, n in enumerate(sizes)))
    assert p["episode_count"] == count == len(parts) == len(p["episodes"])
    assert "".join(x["text"] for x in parts) == story and R.check_parts(story, parts, "mystery") == []
    assert [e["is_final"] for e in p["episodes"]] == [False] * (count - 1) + [True] and "payoff" in p["episodes"][-1] and "cliffhanger" not in p["episodes"][-1]
    assert all(all(e["checks"].values()) for e in p["episodes"]) and str(sum(sizes)) in p["planning_reason"]


@pytest.mark.parametrize("genre", list(R.TYPES))
@pytest.mark.parametrize("sizes,count", [([150], 1), ([110, 110, 110], 3), ([95] * 8, 4)])
def test_every_story_type_may_have_any_number(genre, sizes, count):
    assert plan(*(scene(i, n, ask="किसने झूठ बोला?") for i, n in enumerate(sizes)), genre=genre)[1]["episode_count"] == count


def test_short_story_is_not_stretched():
    story, p, parts = plan(scene(0, 45), scene(1, 50), scene(2, 50), scene(3, 50))
    assert p["episode_count"] == 1 and len(p["episodes"][0]["merged_scenes"]) == 3 and "one complete story" in p["planning_reason"]


def test_filler_is_refused_and_named():
    _, p, why = plan(scene(0, 190), scene(1, 190, reveal=""), scene(2, 190, reveal=""), scene(3, 150))
    assert p is None and "only 2 new reveal" in why and "filler" in why


def test_filler_scene_is_merged_into_a_strong_one():
    _, p, _ = plan(scene(0, 120), scene(1, 60, reveal="", contrast="", urgency="", proof=""), scene(2, 120))
    assert p["episode_count"] == 2


def test_repeated_reveal_counts_once():
    rows = [scene(i, 180, reveal="चाबी दोस्त के पास थी") for i in range(4)]
    assert plan(*rows)[1] is None


@pytest.mark.parametrize("missing", ["reveal", "contrast", "urgency", "proof"])
def test_each_principle_is_needed(missing):
    _, p, why = plan(scene(0, 150, **{missing: ""}))
    assert p is None and missing in why


def test_invented_proof_does_not_count():
    assert plan(scene(0, 150, proof_words="सोने का हार"))[1] is None


def test_no_break_where_nobody_is_curious():
    _, p, _ = plan(scene(0, 100), scene(1, 100, pull=0), scene(2, 100), scene(3, 100))
    ends = [sum(x["words"] for x in p["episodes"][:i + 1]) for i in range(len(p["episodes"]) - 1)]
    assert 200 not in ends                                              # never pauses after the calm second scene


def test_open_central_question_goes_back_to_the_writer():
    def forget(rows):
        rows[-1]["answers"] = rows[-1]["answers"][1:]
    assert "leaves a question open" in plan(scene(0, 100), scene(1, 100), change=forget)[2]
    assert "leaves a question open" in plan(scene(0, 100), scene(1, 100), genre="horror", change=forget)[2]      # Q1 is always the central one


def test_earned_ambiguity_is_allowed_only_for_some_types():
    def small(rows):
        rows[1]["opens"].append(dict(id="Q9", text="क्या वह फिर आएगी?"))
    rows = [scene(0, 100), scene(1, 100), scene(2, 100)]
    assert plan(*rows, genre="horror", change=small)[1]["continuity"]["questions_left_open"] == ["क्या वह फिर आएगी?"]
    assert plan(*rows, genre="mystery", change=small)[1] is None


@pytest.mark.parametrize("starts", [[2, 5], [1, 1], [1, 9999], [5, 1], [1, "3"], [], [1, True]])
def test_bad_boundaries_are_refused(starts):
    story, _ = build(scene(0, 100), scene(1, 100))
    with pytest.raises(ValueError):
        E.scenes(story, dict(scenes=[dict(start=n) for n in starts]))


def test_missing_doubled_or_reordered_text_and_numbers_are_found():
    story, _, parts = plan(*(scene(i, 110) for i in range(3)))
    for change in (lambda p: p.pop(1), lambda p: p.insert(1, dict(p[0])), lambda p: p.reverse(), lambda p: p[1].update(part=5), lambda p: p[0].update(text=p[0]["text"] + "नया।"), lambda p: p[1].update(reveal=""), lambda p: p[-1].update(cliffhanger="फिर?")):
        bad = copy.deepcopy(parts)
        change(bad)
        assert R.check_parts(story, bad, "mystery")


def test_safeguard_against_endless_series():
    _, p, why = plan(*(scene(i, 200) for i in range(10)))
    assert p is None and "at most" in why


# ---------- the whole flow ----------
def short(text_lines):
    from mystery.tests.studio_fakes import story
    return lambda user: draft(3, story=story(3, 0, text_lines))


@pytest.mark.parametrize("lines_of,count", [(16, 1), (34, 2), (56, 3), (100, 5)])
def test_flow_from_one_to_many_episodes(monkeypatch, tmp_path, lines_of, count):
    w = World(monkeypatch, tmp_path)
    w.plan["gemini", "write"] = short(lines_of)
    s = w.run("mystery")
    assert s["status"] == "ready" and len(s["parts"]) == count == w.store.stock() == s["plan"]["episode_count"]
    assert [x["script"]["series"]["of"] for x in s["scripts"]] == [count] * count and all(problems(x["script"]) == [] for x in s["scripts"])
    order = [c[1] for c in w.calls]
    assert order.count("split") == 1 and order.index("split") > order.index("review")          # one AI call, and only after approval
    first = next(c for c in w.calls if c[1] == "write")
    assert "Never think about episodes" in first[2] and not any(x in first[2] + first[3] for x in ("4 or 5", "four or five", "four parts", "five episodes"))
    text = report.markdown(s)
    assert "## Episode plan" in text and f"Episodes: **{count}**" in text and "Why:" in text


def test_single_episode_is_published_and_the_type_moves_on(monkeypatch, tmp_path):
    w = World(monkeypatch, tmp_path)
    w.plan["gemini", "write"] = short(16)
    s = w.run("horror")
    st = s["scripts"][0]["script"]
    assert "Part" not in st["caption"] and st["shots"][-1]["purpose"] != "cliffhanger" and "Part 1/1" not in live_queue.readable(st)
    prompt = next(c for c in w.calls if c[1] == "shots")[2]
    assert "COMPLETE story" in prompt and "purpose 'cliffhanger'" not in prompt.split("STORY RULES")[0]
    got = w.store.take("job", 5)
    assert w.store.load(s["id"])["status"] == "ready" and w.store.confirm(got["story_id"], 1, "job", 6)
    assert w.store.load(s["id"])["status"] == "published" and w.store.stock() == 0 and flow.sequence(w.store) == "mystery"


def test_reserve_counts_episodes_of_mixed_stories(monkeypatch, tmp_path):
    w = World(monkeypatch, tmp_path)
    sizes, real = iter([16, 56, 34, 34]), w.default
    w.default = lambda stage, user: draft(w.tag, story=__import__("mystery.tests.studio_fakes", fromlist=["story"]).story(w.tag, 0, next(sizes))) if stage == "write" and not setattr(w, "tag", w.tag + 1) else real(stage, user)
    studio.refill(w.store, w.ai, new=4, clock=w.clock, notify=lambda s: None, say=lambda t: None)
    assert [q["part"] for q in w.store.queue()] == [1, 1, 2, 3, 1, 2, 1, 2] and w.store.stock() == 8           # 1 + 3 + 2 was not enough for 7
    assert flow.sequence(w.store) == "interactive"                      # one step per story, not per episode


def test_stretched_story_returns_through_the_normal_review(monkeypatch, tmp_path):
    w = World(monkeypatch, tmp_path)
    n = []
    def split(user):
        n.append(1)
        data = analysis(user)
        if len(n) <= 2:
            for r in data["scenes"][1:]:
                r["reveal"] = ""
        return data
    w.plan["gemini", "split"] = split
    s = w.run("mystery")
    order = [c[1] for c in w.calls]
    assert s["status"] == "ready" and s["revision"] == 1 and len(n) == 3
    assert order[order.index("split") + 2:][:2] == ["write", "review"] and any(i["by"] == "planner" and i["state"] == "resolved" for i in s["issues"])


def test_planner_outage_is_resumed(monkeypatch, tmp_path):
    w = World(monkeypatch, tmp_path)
    for p in ("gemini", "groq", "cloudflare"):
        w.plan[p, "split"] = lambda user: Outage("503")
    s = w.run()
    assert s["status"] == "paused" and s["stage"] == "split"
    w.plan, calls = {}, len(w.calls)
    w.clock.now += 9999
    s = w.fresh().resume(w.store.load(s["id"]))
    assert s["status"] == "ready" and "write" not in [c[1] for c in w.calls[calls:]] and "review" not in [c[1] for c in w.calls[calls:]]


def test_old_four_part_stories_still_work():
    assert all(problems(x) == [] for x in PART)
    s = dict(scripts=[], plan=None)
    five = copy.deepcopy(PART[1])
    five["series"]["parts"].insert(3, dict(part=4, title="x", reveal="बिल्कुल नई सच्चाई यहाँ", cliffhanger="फिर क्या?"))
    five["series"]["of"] = 5
    assert problems(five) == [] and s["plan"] is None


def test_scares_are_only_needed_in_horror():
    st = copy.deepcopy(PART[1])
    for x in st["shots"]:
        x["scene"].pop("scare", None)
        x["scene"]["fx"] = [f for f in x["scene"].get("fx") or [] if f not in ("eyes", "shadow", "window_lit")]
    st["scares_needed"] = R.TYPES["mystery"]["scares"]
    assert not any(r == "SCARE-001" for r, _ in problems(st))
    st["scares_needed"] = R.TYPES["horror"]["scares"]
    assert any(r == "SCARE-001" for r, _ in problems(st))
    st.pop("scares_needed")
    assert any(r == "SCARE-001" for r, _ in problems(st))               # scripts of the live writer keep the old rule


def test_live_queue_handles_single_and_mixed_serials():
    class Writer:
        def plan_series(self, h):
            n = [1, 3, 2][len(h) % 3]
            return dict(id=f"s{len(h)}", series_title=f"T{len(h)}", premise="p", secret="s", cast={}, parts=[dict(part=i + 1, reveal="r") for i in range(n)])
        def write_part(self, pl, p, told): return dict(title=f"{pl['id']}-{p}", series_title="t", series=dict(id=pl["id"], part=p, of=len(pl["parts"])), shots=[dict(narration="n")])
        def summary(self, s): return "n"
    s, seen = live_queue.load("none"), []
    for _ in range(14):
        st = live_queue.pick(s, W=Writer())
        live_queue.ahead(s, st, W=Writer())
        live_queue.advance(s, st)
        seen.append((st["series"]["id"], st["series"]["part"]))
    assert len(set(seen)) == 14 and all(b[1] == 1 or b == (a[0], a[1] + 1) for a, b in zip(seen, seen[1:]))


def test_registry_is_complete_and_easy_to_extend():
    assert R.RULES["genres"] == ["horror", "mystery", "suspense", "psychological", "interactive"] and R.TYPES["emotional"]["slot"] == "morning"
    keys = {k for t in R.TYPES.values() for k in t}
    assert all(set(t) == keys and all(v != "" for v in t.values()) for t in R.TYPES.values()) and len({t["boundary"] for t in R.TYPES.values()}) == len(R.TYPES)


def test_nothing_in_the_code_demands_four_or_five():
    for name in ("studio_flow.py", "studio_episodes.py", "studio_rules.py", "studio_rules.json", "studio_run.py", "story_studio.py", "writer.py", "validate_retention.py", "episode.py"):
        text = (R.HERE / name).read_text(encoding="utf-8")
        assert not any(x in text for x in ("4 or 5", "four or five", "(4, 5)", "4 <= of", "4<=len")), name
