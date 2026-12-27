"""Real CrewAI tasks, with a network-free model boundary for every test."""
from types import SimpleNamespace
import pytest
from powerwise.crew_residents import paired, MODEL
from powerwise.residents import Resident
from tests.test_workflow import dashboard, click

team = [Resident("Sara", 2, 0, 8), Resident("Ahmed", 4, 2, 8)]


def test_holdout_changes_delivery():
    prompts = []

    def hold(prompt):
        prompts.append(prompt)
        return "4" if 'own_id": 2' in prompt else "3"

    result = paired(team, 150, 100, 1, "counter", hold)
    baseline = result["rules"][0]
    event = result["crew"][0]
    assert event["first"] == baseline["first"]
    assert baseline["lengths"] == (2, 4)
    assert event["lengths"] == (0, 4)
    assert len(prompts) == 2 and event["calls"] == 0
    assert all("Sara" not in t and "Ahmed" not in t for t in prompts)
    assert 'private_minimum_min": 60' in prompts[0]
    assert 'private_minimum_min": 30' in prompts[1]
    assert 'previous_public_replies": [[2, 60]]' in prompts[1]


def test_bad_mode():
    with pytest.raises(ValueError):
        paired(team, 150, 100, 1, "memory", lambda p: "1")


def test_no_conflict_no_inference():
    def fail(_):
        pytest.fail("unexpected call")

    assert paired(team, 200, 100, 1, "counter", fail)["crew"][0]["calls"] == 0


def test_ui_with_stub(dashboard, monkeypatch):
    import openai

    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-only")
    calls = []

    class Client:
        def __init__(self, **kwargs):
            assert kwargs["max_retries"] == 0
            self.chat = SimpleNamespace(completions=self)

        def create(self, **kwargs):
            calls.append(kwargs)
            assert kwargs["model"] == MODEL == "gpt-4o-mini"
            assert kwargs["max_completion_tokens"] == 100
            code = "4" if len(calls) == 1 else "2"
            message = SimpleNamespace(
                content='{"code":"' + code + '","statement":"Test statement."}'
            )
            return SimpleNamespace(
                usage=SimpleNamespace(total_tokens=125),
                choices=[SimpleNamespace(message=message)],
            )

    monkeypatch.setattr(openai, "OpenAI", Client)
    click(dashboard, "Run resident simulation")
    button = next(b for b in dashboard.button if b.label.startswith("Run CrewAI"))
    assert button.disabled and not calls
    next(
        c for c in dashboard.checkbox if c.label.startswith("Allow paid")
    ).check().run()
    click(dashboard, button.label)
    assert len(calls) == 2
    assert dashboard.session_state.pair_output["crew"][0]["tokens"] == 250
    dashboard.run()
    assert not dashboard.exception
    assert len(calls) == 2


def test_preview(dashboard, monkeypatch):
    import openai

    def blocked(**kwargs):
        pytest.fail("Preview tried to create an OpenAI client")

    monkeypatch.setattr(openai, "OpenAI", blocked)
    click(dashboard, "Run resident simulation")
    click(dashboard, "Free preview · scripted holdouts")
    assert dashboard.session_state.pair_source == "preview"
    assert dashboard.session_state.pair_output["crew"][0]["lengths"] == (0, 4)
    assert dashboard.session_state.pair_output["rules"][0]["lengths"] == (2, 4)
    click(dashboard, "Clear comparison")
    assert next(
        b for b in dashboard.button if b.label == "Run CrewAI comparison"
    ).disabled
