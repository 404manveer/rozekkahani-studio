import json
import subprocess
import pytest
from mystery import usage_sync as u
from mystery.studio_run import snapshot


def sample():
    return {"private": "never send", "rate_limits": {
        "five_hour": dict(used_percentage=45, resets_at=5000),
        "seven_day": dict(used_percentage=67, resets_at=9000)}}


def test_bridge(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: calls.append((cmd, kw["input"])))
    payload = sample()
    u.sync(payload, tmp_path, 100)
    u.sync(payload, tmp_path, 101)
    assert len(calls) == 1 and calls[0][0][-1] == u.REPO
    assert json.loads(calls[0][1]) == dict(session=45, weekly=67, at=100, expires=5000)
    monkeypatch.setenv("STUDIO_USAGE_JSON", calls[0][1])
    monkeypatch.setattr(u.time, "time", lambda: 120)
    assert snapshot().allows_claude()
    payload["rate_limits"]["seven_day"]["used_percentage"] = 80
    u.sync(payload, tmp_path, 108)
    assert len(calls) == 2
    monkeypatch.setenv("STUDIO_USAGE_JSON", calls[-1][1])
    assert not snapshot().allows_claude()


@pytest.mark.parametrize("value", [None, True, -1, 101, "45"])
def test_invalid(value):
    obj = sample()
    obj["rate_limits"]["five_hour"]["used_percentage"] = value
    assert u.reading(obj, 100) is None
    assert u.reading(sample(), 5000) is None
    assert u.reading({}, 100) is None


def test_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: None)
    file = tmp_path / "settings.json"
    file.write_text('{"other":1}')
    u.configure(tmp_path)
    assert json.loads(file.read_text())["other"] == 1
    u.configure(tmp_path, True)
    assert json.loads(file.read_text()) == {"other": 1}
    file.write_text('{"statusLine":{"command":"custom"}}')
    with pytest.raises(SystemExit):
        u.configure(tmp_path)
    assert json.loads(file.read_text())["statusLine"]["command"] == "custom"


def test_no_cache_on_failure(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise subprocess.TimeoutExpired("gh", 8)
    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(subprocess.TimeoutExpired):
        u.sync(sample(), tmp_path, 100)
    assert not list(tmp_path.iterdir())
