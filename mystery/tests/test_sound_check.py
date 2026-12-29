"""A film with a missing voice must never pass, in the evening flow or the morning flow (found 29 Dec 2026)."""
import json, os, subprocess, sys, wave
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "mystery"))
import qa_opening, qa_sound

SR = 16000


def voice(seed, seconds=1.5):
    "a stand-in for a spoken line: its own noise, so one line can never be mistaken for another"
    x = np.random.default_rng(seed).normal(0, .12, int(seconds * SR))
    return x * (.6 + .4 * np.sin(np.linspace(0, 18, len(x))))


def save(path, x):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def film(path, seconds, placed, wind=.02, colour="red"):
    "a small film: wind all the way, and the given voices at their times"
    x = np.random.default_rng(99).normal(0, wind, int(seconds * SR))
    for at, v in placed:
        a = int(at * SR); x[a:a + len(v)] += v[:len(x) - a]
    sound = str(path) + ".wav"; save(sound, x)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={colour}:s=108x192:r=10:d={seconds}", "-i", sound,
                    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(path)], check=True)
    return str(path)


# ---------------------------------------------------------------- evening

@pytest.fixture
def evening(tmp_path):
    lines, end = [voice(1), voice(2)], voice(3)
    for name, v in (("a.wav", lines[0]), ("b.wav", lines[1]), ("end.wav", end)):
        save(tmp_path / name, v)
    json.dump([dict(n=1, t1=2.5, clips=[dict(f="a.wav", t=.5)]), dict(n=2, t1=5.0, clips=[dict(f="b.wav", t=3.0)])], open(tmp_path / "timeline.json", "w"))
    return tmp_path, [(.5, lines[0]), (3.0, lines[1]), (10.0, end)]


def test_evening_good_film_passes(evening):
    work, placed = evening
    assert qa_sound.check(film(work / "f.mp4", 13, placed), str(work))[0] == []


@pytest.mark.parametrize("lost,word", [(0, "shot 1"), (1, "shot 2"), (2, "closing")])
def test_evening_one_missing_voice_is_found_under_the_wind(evening, lost, word):
    work, placed = evening
    found = qa_sound.check(film(work / "f.mp4", 13, [p for i, p in enumerate(placed) if i != lost]), str(work))[0]
    assert len(found) == 1 and word in found[0]


def test_evening_wind_without_any_voice_fails(evening):
    work, _ = evening
    assert len(qa_sound.check(film(work / "f.mp4", 13, [], wind=.1), str(work))[0]) == 3


def test_evening_silent_track_and_empty_clip_fail(evening):
    work, placed = evening
    assert qa_sound.check(film(work / "s.mp4", 13, [], wind=0), str(work))[0] == ["the sound track is empty"]
    save(work / "a.wav", np.zeros(SR))
    assert "silent or cut off" in qa_sound.check(film(work / "f.mp4", 13, placed), str(work))[0][0]
    os.remove(work / "a.wav")
    assert "cannot be read" in qa_sound.check(str(work / "f.mp4"), str(work))[0][0]


def test_opening_check_waits_for_a_voice_that_is_really_heard(evening):
    work, placed = evening
    good = qa_opening.measure(film(work / "f.mp4", 13, placed), timeline=str(work / "timeline.json"))
    quiet = qa_opening.measure(film(work / "q.mp4", 13, [], wind=.1), timeline=str(work / "timeline.json"))
    assert good["first_word"] == .5 and "first_word" not in good["weak"]
    assert "first_word" in quiet["weak"]


# ---------------------------------------------------------------- morning

def morning(tmp_path, lost=()):
    "the files the morning job leaves behind: the voice list from the engine, the closing card record and its spoken line"
    out = tmp_path / "out"; (out / "outro_work" / "render" / "assets").mkdir(parents=True)
    lines, end = [voice(1), voice(2)], voice(3)
    for i, v in enumerate(lines):
        save(out / f"nar{i}.wav", v)
    save(out / "outro_work" / "render" / "assets" / "closing.wav", end)
    json.dump([dict(shot=i, file=str(out / f"nar{i}.wav"), start=s, words=4) for i, s in enumerate((.35, 3.0))], open(out / "final.mp4.voices.json", "w"))
    json.dump(dict(card_s=4.0, voice_start=1.0, narration_s=1.5), open(out / "outro.json", "w"))
    placed = [p for n, p in (("1", (.35, lines[0])), ("2", (3.0, lines[1])), ("end", (6.0, end))) if n not in lost]
    return out, film(out / "final.mp4", 9, placed)


def run(out, mp4):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "mystery", "qa_sound.py"), "--morning", mp4, str(out)], capture_output=True, text=True)
    stop = out / "stop.txt"
    return r.returncode, stop.read_text(encoding="utf-8") if stop.exists() else ""


def test_morning_good_film_passes_and_holds_nothing(tmp_path):
    assert run(*morning(tmp_path)) == (0, "")


@pytest.mark.parametrize("lost,word", [("1", "shot 1"), ("2", "shot 2"), ("end", "closing")])
def test_morning_missing_voice_holds_the_auto_post(tmp_path, lost, word):
    out, mp4 = morning(tmp_path, lost=(lost,))
    code, stop = run(out, mp4)
    assert code == 1 and stop.startswith("Voice: ") and word in stop
    gate = subprocess.run([sys.executable, "-m", "director.publish_gate", str(out)], cwd=ROOT, capture_output=True, text=True, check=True)
    got = json.loads(gate.stdout)
    assert got["hold"] and any(x.startswith("Voice: ") for x in got["stop"])


def test_morning_without_the_voice_list_holds_the_auto_post(tmp_path):
    out, mp4 = morning(tmp_path)
    os.remove(out / "final.mp4.voices.json")
    code, stop = run(out, mp4)
    assert code == 1 and "could not be checked" in stop


def test_morning_job_checks_the_film_that_is_really_sent():
    job = open(os.path.join(ROOT, ".github", "workflows", "make-video.yml"), encoding="utf-8").read()
    check = job.index("qa_sound.py --morning")
    assert job.index("name: V2 animation") < check < job.index("name: Send video to Telegram")
    assert "voices.json" in open(os.path.join(ROOT, "engine_patch", "make.py"), encoding="utf-8").read()


def test_every_workflow_file_can_be_read_by_github():
    "one unquoted colon stopped the whole morning workflow from loading (29 Dec 2026)"
    yaml = pytest.importorskip("yaml")
    folder = os.path.join(ROOT, ".github", "workflows")
    for name in os.listdir(folder):
        if name.endswith((".yml", ".yaml")):
            assert yaml.safe_load(open(os.path.join(folder, name), encoding="utf-8"))["jobs"], name
