"""No provider, key, or shared production database required."""

import pytest
from pydantic import ValidationError
from web.simulation import Household, Scenario, archive, example, simulate


@pytest.fixture
def match():
    home, case = example()
    return home.model_dump(), case.model_dump()


def test_rules_never_create_a_client(match, monkeypatch):
    import openai

    def reject(*args, **kwargs):
        raise AssertionError("Network model disabled")

    monkeypatch.setattr(openai, "OpenAI", reject)
    result = simulate(*match, "rules")
    assert set(result["results"]) == {"rules"} and result["source"] == "offline"
    with pytest.raises(ValueError, match="disabled"):
        simulate(*match, "live")


@pytest.mark.parametrize(
    "change",
    [
        dict(shorter=60, minutes=60),
        dict(eco_watts=200),
        dict(surge=10),
        dict(earliest=60, deadline=75),
        dict(owner="Nobody"),
        dict(minutes=20),
    ],
)
def test_bad_appliances_are_rejected(match, change):
    home = match[0]
    home["appliances"][8].update(change)
    with pytest.raises(ValidationError):
        Household.model_validate(home)


def test_bad_households_and_scenarios_are_rejected(match):
    home, case = match
    with pytest.raises(ValidationError):
        Scenario.model_validate(dict(case, surge=case["inverter"] - 1))
    with pytest.raises(ValidationError):
        Scenario.model_validate(dict(case, start="25:00"))
    home["people"][0]["name"] = "Shared"
    with pytest.raises(ValidationError):
        Household.model_validate(home)


def test_archive_and_crew_tasks(monkeypatch):
    import openai

    def reject(*args, **kwargs):
        raise AssertionError("Only recorded decisions allowed.")

    monkeypatch.setattr(openai, "OpenAI", reject)
    for seed in range(2000, 2024):
        pair = archive(seed, verify=seed == 2000)
        assert pair["source"] == "recorded"
        assert len(pair["results"]["crew"][0]["load"]) == 8
