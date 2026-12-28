"""Plain-language drafts and playing one resident, without a network."""

import json
from types import SimpleNamespace as N
import openai
import pytest
from powerwise.assistant import draft, offset
from web.simulation import Decision, Play, example, play, simulate, understand

CASE = dict(start="18:00", hours=4)
OWN = [(4, example()[0].appliances[4].model_dump())]


def change(**more):
    base = dict(target="A5", name="", watts=0, minutes=0, start="", finish="", priority="unchanged", guessed=[])
    return {**base, **more}


def test_clock_times_become_offsets():
    assert offset("20:00", "18:00") == 120
    assert offset("01:15", "22:30") == 165
    assert offset("8pm", "18:00") is None


def test_draft_fits_the_time_before_an_event():
    item = draft(change(minutes=170, finish="20:10", priority="critical"), OWN, "Sara", CASE, "")
    assert (item["after"]["deadline"], item["after"]["minutes"]) == (120, 120)
    assert "reduced" in item["notes"][0]
    assert item["before"]["deadline"] == 180 and item["index"] == 4


def test_draft_reports_times_outside_the_outage_and_ignores_no_change():
    item = draft(change(finish="13:00", priority="flexible"), OWN, "Sara", CASE, "")
    assert item["after"]["deadline"] == 180 and "outside" in item["notes"][0]
    assert draft(change(), OWN, "Sara", CASE, "") is None


def test_morning_reading_of_an_evening_event_is_corrected():
    item = draft(change(finish="08:00", guessed=["finish"]), OWN, "Sara", CASE, "")
    assert item["after"]["deadline"] == 120 and item["guessed"] == ["times"]
    assert "12 hours later" in item["notes"][0]


def test_new_appliance_marks_guessed_power():
    new = change(target="new", name="Exam laptop", watts=65, minutes=50)
    item = draft(new, OWN, "Sara", CASE, "charge it")
    assert item["after"]["name"] == "Exam laptop 2" and item["after"]["minutes"] == 60
    assert item["guessed"] == ["watts"]
    assert "watts" not in draft(new, OWN, "Sara", CASE, "it uses 65 W")["guessed"]


@pytest.fixture
def ai(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.setenv("POWERWISE_ALLOW_PAID", "1")
    log = N(calls=[], reply=None)

    class Client:
        def __init__(self, **kwargs):
            self.chat = N(completions=self)

        def create(self, **kwargs):
            log.calls.append(kwargs)
            text = json.dumps(log.reply)
            return N(usage=N(total_tokens=7), choices=[N(message=N(content=text))])

    monkeypatch.setattr(openai, "OpenAI", Client)
    return log


def test_understand_drafts_only_own_appliances(ai):
    home, case = (x.model_dump() for x in example())
    ai.reply = dict(changes=[change(finish="20:00")], question="", statement="Laptop before 8.")
    result = understand(home, case, "Sara", "exam at 8")
    assert result["changes"][0]["after"]["deadline"] == 120
    assert result["understood"] == "Laptop before 8."
    fields = ai.calls[0]["response_format"]["json_schema"]["schema"]["properties"]
    assert fields["changes"]["items"]["properties"]["target"]["enum"] == ["A5", "A6", "new"]
    assert "Ahmed" not in str(ai.calls)
    ai.reply = dict(changes=[change(priority="critical")], question="", statement="Same.")
    assert understand(home, case, "Sara", "exam")["covered"] == ["Exam laptop"]
    with pytest.raises(ValueError, match="resident"):
        understand(home, case, "Nobody", "hello")


def test_understand_needs_live_ai():
    home, case = (x.model_dump() for x in example())
    with pytest.raises(ValueError, match="disabled"):
        understand(home, case, "Sara", "exam at 8")


def request(decisions, others="rules", person="Zoya"):
    return Play(home=1, scenario=1, person=person, others=others, decisions=decisions)


def test_play_pauses_then_finishes():
    home, case = (x.model_dump() for x in example())
    asked = play(home, case, request([]))
    assert asked["waiting"] and [o["id"] for o in asked["facts"]["options"]] == ["9-short"]
    assert asked["messages"][-1][1] == "Ahmed"
    yes = play(home, case, request([Decision(person="Zoya", accept=["9-short"], reason="Fine")]))
    # The same choice as the rules must give the same plan.
    assert yes["results"]["you"][0]["results"] == yes["results"]["rules"][0]["results"]
    assert yes["results"]["rules"][0]["results"] == simulate(home, dict(case, steps=1), "rules")["results"]["rules"][0]["results"]
    refuse = Decision(person="Zoya", accept=[])
    again = play(home, case, request([refuse]))
    assert again["waiting"] and again["facts"]["round"] == 2
    done = play(home, case, request([refuse, refuse]))
    assert done["results"]["you"][0]["results"][8]["status"] in ("full", "deferred")
    assert done["player"] == "Zoya" and done["asked"]


def test_play_rejects_invalid_choices():
    home, case = (x.model_dump() for x in example())
    with pytest.raises(ValueError, match="invalid concession"):
        play(home, case, request([Decision(person="Zoya", accept=["1-eco"])]))
    with pytest.raises(ValueError, match="out of order"):
        play(home, case, request([Decision(person="Sara", accept=[])]))


def test_play_with_ai_never_asks_the_ai_twice(ai):
    home, case = (x.model_dump() for x in example())
    ai.reply = dict(accept=[], statement="No.")
    asked = play(home, case, request([], "live"))
    assert len(ai.calls) == 2 and [d["person"] for d in asked["decisions"]] == ["Sara", "Ahmed"]
    log = [Decision(**d) for d in asked["decisions"]] + [Decision(person="Zoya", accept=[])]
    second = play(home, case, request(log, "live"))
    assert second["waiting"] and len(ai.calls) == 5
    assert "Zoya" not in str(ai.calls)
