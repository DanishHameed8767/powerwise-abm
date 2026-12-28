"""Live provider selection and failures, using fake clients only."""

import json
from types import SimpleNamespace as N
import httpx
import openai
import pytest
from fastapi.testclient import TestClient
from powerwise import providers
from web.api import app
from web.simulation import simulate

HOME = dict(
    name="Test",
    people=[dict(name="Sara", role="Student"), dict(name="Ahmed", role="")],
    appliances=[
        dict(name="TV", owner=n, watts=100, minutes=120, priority=1, shorter=60)
        for n in ("Sara", "Ahmed")
    ],
)
# Too little energy for either full request, so each resident is asked in both rounds.
CASE = dict(
    name="Test", start="18:00", hours=2, steps=1, battery_wh=200, depth=100,
    efficiency=100, reserve_wh=0, recharge_wh=200, inverter=1000, surge=1000,
)


def error(kind, status, headers=None):
    request = httpx.Request("POST", "https://test.invalid")
    return kind("x", response=httpx.Response(status, headers=headers, request=request), body=None)


@pytest.fixture
def groq(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.setenv("POWERWISE_ALLOW_PAID", "1")
    log = N(clients=[], calls=[], errors=[], sleeps=[], content=None, accept=True)

    class Client:
        def __init__(self, **kwargs):
            log.clients.append(kwargs)
            self.chat = N(completions=self)

        def create(self, **kwargs):
            log.calls.append(kwargs)
            if log.errors:
                raise log.errors.pop(0)
            fields = kwargs["response_format"]["json_schema"]["schema"]["properties"]
            ids = fields["accept"]["items"]["enum"]
            reply = dict(accept=ids if log.accept else [], statement="Fine.")
            text = log.content or json.dumps(reply)
            return N(usage=N(total_tokens=9), choices=[N(message=N(content=text))])

    monkeypatch.setattr(openai, "OpenAI", Client)
    monkeypatch.setattr(providers.time, "sleep", log.sleeps.append)
    return log


def test_groq_run(groq):
    result = simulate(HOME, CASE, "live")
    assert result["model"] == "gpt-oss-20b via Groq"
    assert groq.clients[0]["base_url"] == "https://api.groq.com/openai/v1"
    assert groq.clients[0]["api_key"] == "test-only"
    assert [c["model"] for c in groq.calls] == ["openai/gpt-oss-20b"] * 2
    assert groq.calls[0]["max_completion_tokens"] == 512
    event = result["results"]["crew"][0]
    assert [x["status"] for x in event["results"]] == ["short", "short"]
    assert event["calls"] == 2 and event["tokens"] == 18
    assert "test-only" not in json.dumps(result)
    assert "Sara" not in str(groq.calls)


@pytest.mark.parametrize(
    "failure,message",
    [
        (error(openai.AuthenticationError, 401), "rejected the API key"),
        (error(openai.RateLimitError, 429, {"retry-after": "9000"}), "quota"),
        (error(openai.BadRequestError, 400), "HTTP 400"),
        (openai.APIConnectionError(request=httpx.Request("POST", "https://x")), "internet"),
    ],
)
def test_failures_are_readable(groq, failure, message):
    groq.errors.append(failure)
    with pytest.raises(ValueError, match=message):
        simulate(HOME, CASE, "live")
    assert len(groq.calls) == 1


def test_short_rate_limit_retries_once(groq):
    groq.errors.append(error(openai.RateLimitError, 429, {"retry-after": "3"}))
    simulate(HOME, CASE, "live")
    assert groq.sleeps == [3] and len(groq.calls) == 3


def test_malformed_reply_is_retried_once(groq):
    bad = error(openai.BadRequestError, 400)
    bad.body = {"code": "json_validate_failed"}
    groq.errors.append(bad)
    simulate(HOME, CASE, "live")
    assert len(groq.calls) == 3


def test_truncated_reply(groq):
    groq.content = '{"code":'
    with pytest.raises(ValueError, match="incomplete reply"):
        simulate(HOME, CASE, "live")


def test_refusal_reaches_the_schedule(groq):
    groq.accept = False
    event = simulate(HOME, CASE, "live")["results"]["crew"][0]
    assert [x["status"] for x in event["results"]] == ["full", "deferred"]
    assert event["calls"] == 4


def test_pacing(groq):
    simulate(HOME, dict(CASE, steps=5), "live")
    assert len(groq.calls) == 10
    assert len(groq.sleeps) == 1 and groq.sleeps[0] > 50


def test_selection_and_mode(monkeypatch, tmp_path):
    client = TestClient(app)
    assert client.get("/api/mode").json()["live"] is False
    env = tmp_path / "settings"
    env.write_text("POWERWISE_ALLOW_PAID=1\nPOWERWISE_PROVIDER=gemini\nGEMINI_API_KEY=\n")
    monkeypatch.setattr(providers, "ENV_FILE", env)
    assert client.get("/api/mode").json()["live"] is False
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    mode = client.get("/api/mode")
    assert mode.json()["live"] is True and "Gemini" in mode.json()["model"]
    assert "test-only" not in mode.text
    monkeypatch.setenv("POWERWISE_PROVIDER", "typo")
    assert client.get("/api/mode").json()["live"] is False
