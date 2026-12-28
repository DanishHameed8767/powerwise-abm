"""No provider, key, or shared production database required."""

import pytest
from web.simulation import simulate, archive


@pytest.fixture
def match():
    home = dict(
        name="Test",
        people=[
            dict(
                name="A",
                device="Laptop",
                watts=80,
                minimum=15,
                earliest=0,
                deadline=120,
            ),
            dict(
                name="B",
                device="Screen",
                watts=160,
                minimum=60,
                earliest=0,
                deadline=120,
            ),
        ],
    )
    case = dict(
        name="Test",
        wh=200,
        reserve=20,
        watts=160,
        steps=3,
        policy="memory",
        study=False,
    )
    return home, case


def test_paired_loads(match, monkeypatch):
    import openai

    def reject(*args, **kwargs):
        raise AssertionError("Network model disabled")

    monkeypatch.setattr(openai, "OpenAI", reject)
    result = simulate(*match, "both")
    assert set(result["results"]) == {"rules", "crew"}
    for events in result["results"].values():
        assert len(events) == 3
        for event in events:
            assert max(event["load"]) <= 160
            assert sum(event["load"]) <= 180 * 4
            assert sum(event["load"]) == sum(
                n * w for n, w in zip(event["lengths"], [80, 160])
            )
            assert not event.get("calls")


def test_disabled_provider_and_study(match, monkeypatch):
    monkeypatch.delenv("POWERWISE_ALLOW_PAID", raising=False)
    with pytest.raises(ValueError, match="disabled"):
        simulate(*match, "live")
    match[1]["study"] = True
    with pytest.raises(ValueError, match="100 W"):
        simulate(*match, "rules")


def test_archive_and_crew_tasks(monkeypatch):
    import openai

    def reject(*args, **kwargs):
        raise AssertionError("Only recorded decisions allowed.")

    monkeypatch.setattr(openai, "OpenAI", reject)
    for seed in range(2000, 2024):
        pair = archive(seed, verify=seed == 2000)
        assert pair["source"] == "recorded"
        assert len(pair["results"]["crew"][0]["load"]) == 8


def test_gpt_transport_with_local_client_only(match, monkeypatch):
    """Exercise the optional transport through matched web simulation without a network."""
    from types import SimpleNamespace
    import openai

    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=self)

        def create(self, **kwargs):
            calls.append(kwargs["model"])
            choices = kwargs["response_format"]["json_schema"]["schema"]["properties"][
                "code"
            ]["enum"]
            answer = max(choices, key=int)
            message = SimpleNamespace(
                content='{"code":"'
                + answer
                + '","statement":"I accept this duration."}'
            )
            return SimpleNamespace(
                choices=[SimpleNamespace(message=message)],
                usage=SimpleNamespace(total_tokens=50),
            )

    monkeypatch.setattr(openai, "OpenAI", FakeClient)
    monkeypatch.setenv("POWERWISE_ALLOW_PAID", "1")
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    home, case = match
    case.update(wh=150, reserve=0, steps=1, policy="counter", watts=100)
    for p in home["people"]:
        p["watts"] = 100
    result = simulate(home, case, "live")
    event = result["results"]["crew"][0]
    assert calls == ["gpt-4o-mini"] * 2
    assert event["tokens"] == 100 and event["calls"] == 2
