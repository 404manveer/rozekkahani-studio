import io
import json
from subprocess import CompletedProcess
from urllib.error import HTTPError

import pytest
from mystery import studio_run as s


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    for key in ("STUDIO_USAGE_FILE", "STUDIO_USAGE_JSON", "CLAUDE_CODE_OAUTH_TOKEN", "GROQ_API_KEY", "STUDIO_GEMINI_MODEL"):
        monkeypatch.delenv(key, raising=False)
    for k, v in dict(CF_ACCOUNT_ID="a"*32, CF_API_TOKEN="test", GEMINI_API_KEY="test",
                     STUDIO_FREE_ONLY_CONFIRMED="yes").items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(s, "build_opener", lambda *_: pytest.fail("Unexpected request"))


def google(obj):
    return {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": s.encode(obj)}]}}]}


def plan():
    return {"parts": [dict(start=w, title=w, hook=w, reveal=w, contrast=w, urgency=w,
                           proof=w, cliffhanger="कौन?" if i < 3 else "")
                      for i, w in enumerate("एक दो तीन चार".split())]}


def test_full(monkeypatch, tmp_path, capsys):
    story = "एक दो तीन चार"
    output = tmp_path / "plan.json"
    calls = []

    def request(url, headers, data):
        calls.append(url)
        if url == s.GROQ:
            raise s.Unavailable()
        if url == s.CF.format("a"*32):
            n = calls.count(url)
            return dict(success=True, result=dict(response=s.encode(
                dict(approved=n == 2, feedback="fix urgency"))))
        prompt = data["contents"][0]["parts"][0]["text"]
        if "Divide this" in prompt:
            return google(plan())
        if len(calls) > 1:
            assert "fix urgency" in prompt
            return google(dict(story=story))
        return google(dict(story="पहला ड्राफ्ट"))

    monkeypatch.setenv("GROQ_API_KEY", "fake")
    monkeypatch.setattr(s, "post", request)
    assert s.run("horror", output) == 0
    obj = json.loads(output.read_text())
    assert obj["genre"] == "mystery"
    assert calls.count(s.GROQ) == 1
    assert "".join(p["text"] for p in obj["parts"]) == story
    assert story not in capsys.readouterr().out
    with pytest.raises(s.Hold):
        s.run(None, output)


@pytest.mark.parametrize("code,expected", [(429, s.Unavailable), (503, s.Unavailable),
                                           (401, s.Hold), (403, s.Hold)])
def test_http(monkeypatch, code, expected):
    class Fake:
        def open(self, *args, **kwargs):
            raise HTTPError(s.GROQ, code, "hidden", {}, None)
    monkeypatch.setattr(s, "build_opener", lambda *_: Fake())
    with pytest.raises(expected):
        s.post(s.GOOGLE.format("test"), {}, {})


def test_usage(monkeypatch, tmp_path):
    monkeypatch.setenv("STUDIO_USAGE_FILE", str(tmp_path / "limits"))
    assert not s.snapshot().allows_claude()
    monkeypatch.setattr(s.time, "time", lambda: 100)
    limits = {k: dict(used_percentage=p, resets_at=5000) for k,p in
              [("five_hour", 45), ("seven_day", 70)]}
    monkeypatch.setattr(s.sys, "stdin", io.StringIO(s.encode(dict(rate_limits=limits, secret="never"))))
    s.save_snapshot()
    assert "never" not in (tmp_path / "limits").read_text()
    assert s.snapshot().allows_claude()
    monkeypatch.setattr(s.time, "time", lambda: 1100)
    assert not s.snapshot().allows_claude()


def test_claude(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "fake")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "never")
    def fake(cmd, **kwargs):
        assert "ANTHROPIC_API_KEY" not in kwargs["env"]
        assert cmd[cmd.index("--tools")+1] == ""
        return CompletedProcess(cmd, 1, '{"is_error":true,"result":"rate limit reached"}', "")
    monkeypatch.setattr(s.subprocess, "run", fake)
    with pytest.raises(s.Unavailable):
        s.claude("review")


def test_groq(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake")
    monkeypatch.setattr(s, "post", lambda *_: dict(choices=[dict(finish_reason="stop",
        message=dict(content='{"approved":false,"feedback":"revise"}'))]))
    assert s.review("groq", "review", "draft", ()) == s.Decision(False, "revise")


def test_guard(monkeypatch, tmp_path):
    monkeypatch.delenv("STUDIO_FREE_ONLY_CONFIRMED")
    with pytest.raises(s.Hold):
        s.run(None, tmp_path / "blocked")


def test_moved_boundary(monkeypatch):
    monkeypatch.setattr(s, "gemini", lambda _: plan())
    with pytest.raises(s.Hold):
        s.split("एक तीन दो चार")


@pytest.mark.parametrize("weekly,expected", [(70, "claude"), (80, "groq")])
def test_priority(monkeypatch, tmp_path, weekly, expected):
    monkeypatch.setenv("GROQ_API_KEY", "fake")
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "fake")
    now = s.time.time()
    monkeypatch.setenv("STUDIO_USAGE_JSON", s.encode(dict(
        weekly=weekly, session=45, at=now-1, expires=now+500)))
    monkeypatch.setattr(s, "write", lambda *_: "एक दो तीन चार")
    monkeypatch.setattr(s, "gemini", lambda _: plan())
    calls = []

    def critic(name, *args):
        calls.append(name)
        return s.Decision(True, "reviewed")

    monkeypatch.setattr(s, "review", critic)
    assert s.run(None, tmp_path / "test") == 0
    assert calls[0] == expected
    assert calls == (["claude"] if weekly < 80 else []) + ["groq", "cloudflare"]


def test_writer_outage_uses_existing_alternative(monkeypatch):
    attempts = []

    def generate(prompt, model):
        attempts.append(model)
        if len(attempts) == 1:
            raise s.Unavailable()
        return {"story": "मिट्टी में दो निशान थे।"}

    monkeypatch.setattr(s, "generate", generate)
    assert s.write("mystery", "", "").startswith("मिट्टी")
    assert len(set(attempts)) == 2


@pytest.mark.parametrize("reason,expected", [("MAX_TOKENS", s.Unavailable), ("SAFETY", s.Hold)])
def test_incomplete_output(monkeypatch, reason, expected):
    monkeypatch.setattr(s, "post", lambda *_: {"candidates": [{"finishReason": reason}]})
    with pytest.raises(expected):
        s.generate("test", "gemini-3.5-flash")


def test_cf_structured(monkeypatch):
    def cf(url, headers, data):
        assert data["response_format"]["json_schema"]["required"] == ["approved", "feedback"]
        return {"success": True, "result": {"response": {"approved": False, "feedback": "revise"}}}

    monkeypatch.setattr(s, "post", cf)
    assert s.review("cloudflare", "rubric", "draft", ()) == s.Decision(False, "revise")


@pytest.mark.parametrize("raw", ["{}", "not JSON", '{"weekly":15,"session":12,"at":5,"expires":6}'])
def test_unknown_usage_is_never_permission(monkeypatch, raw):
    monkeypatch.setenv("STUDIO_USAGE_JSON", raw)
    assert not s.snapshot().allows_claude()


def test_chain_real_adapters_with_simulated_transports(monkeypatch, tmp_path):
    now = s.time.time()
    monkeypatch.setenv("STUDIO_USAGE_JSON", s.encode(dict(
        weekly=70, session=42, at=now-1, expires=now+500)))
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "subscription")
    monkeypatch.setenv("GROQ_API_KEY", "backup")
    calls = []

    def limited(cmd, **opts):
        calls.append("claude")
        return CompletedProcess(cmd, 1, '{"is_error":true,"result":"usage limit"}', "")

    def provider(url, headers, body):
        if url == s.GROQ:
            calls.append("groq")
            raise s.Unavailable()
        if url == s.CF.format("a"*32):
            calls.append("cf")
            return dict(success=True, result=dict(response=dict(approved=True, feedback="fair")))
        calls.append("gemini")
        return google(plan() if len(calls) > 1 else {"story": "एक दो तीन चार"})

    monkeypatch.setattr(s.subprocess, "run", limited)
    monkeypatch.setattr(s, "post", provider)
    path = tmp_path / "private.json"
    assert s.run(None, path) == 0
    assert calls == ["gemini", "claude", "groq", "cf", "gemini"]
    assert path.stat().st_mode & 0o077 == 0
    assert "subscription" not in path.read_text()


def test_invalid_critic_halts_before_split(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(s, "write", lambda *_: "कहानी")
    monkeypatch.setattr(s, "post", lambda *_: dict(success=True, result=dict(
        response={"approved": "false", "feedback": "needs repair"})))
    monkeypatch.setattr(s, "split", lambda *_: calls.append("split"))
    path = tmp_path / "private.json"
    with pytest.raises(s.Hold):
        s.run(None, path)
    assert not calls and not path.exists()


def test_bad_writer_json_tries_next_model(monkeypatch):
    calls = []
    def fake(url, headers, body):
        calls.append(url)
        if len(calls) == 1:
            return {"candidates": [{"finishReason": "STOP", "content": {
                "parts": [{"text": '{"story": "incomplete'}]}}]}
        return google({"story": "रात हुई।"})
    monkeypatch.setattr(s, "post", fake)
    assert s.write("mystery", "", "") == "रात हुई।"
    assert len(set(calls)) == 2


def test_corrupt_review_remains_a_hold(monkeypatch):
    monkeypatch.setattr(s, "post", lambda *_: {"success": True, "result": {"response": "invalid"}})
    with pytest.raises(s.Hold):
        s.review("cloudflare", "rubric", "draft", ())


@pytest.mark.parametrize("status,expected", [(429, s.Unavailable), (403, s.Hold), (503, s.Unavailable)])
def test_groq_client_errors(monkeypatch, status, expected):
    import sys
    from types import SimpleNamespace

    class Failure(Exception):
        status_code = status

    def client(**options):
        assert options["max_retries"] == 0
        raise Failure("private diagnostics")

    monkeypatch.setitem(sys.modules, "groq", SimpleNamespace(
        Groq=client, APIStatusError=Failure, APIConnectionError=ConnectionError))
    with pytest.raises(expected) as err:
        s.post(s.GROQ, {}, {})
    assert "private" not in str(err.value)
