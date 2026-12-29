"""Temporal energy limits and real household setup, without a provider call."""

import pytest
from pydantic import ValidationError
from powerwise.household import run_outages
from powerwise.scheduler import Activity, Outage, energy_trace, schedule, validate
from web.simulation import Scenario, play, Play
from tests.test_household import build, item


def test_initial_charge_and_timed_recharge_are_used():
    house, case = build(
        [item("Lamp", "A", 100, 60, 3)],
        initial_charge=50, charger_watts=100, charge_efficiency=80,
        outages=[dict(start="18:00", hours=1), dict(start="20:00", hours=2)],
    )
    a, b = run_outages(house, case)
    assert (a["charge_start"], a["charge_end"], a["grid_minutes"], a["recharge_wh"]) == (500, 400, 60, 80)
    assert (b["start"], b["hours"], b["charge_start"]) == ("20:00", 2, 480)
    assert case.steps == 2 and len(a["load"]) == 4 and len(b["load"]) == 8


def test_next_day_outage_uses_actual_gap_and_caps_recharge():
    house, case = build(
        [item("Lamp", "A", 100, 60, 3)], charger_watts=500, charge_efficiency=100,
        outages=[dict(start="23:00", hours=2), dict(day=1, start="03:00", hours=1)],
    )
    a, b = run_outages(house, case)
    assert a["grid_minutes"] == 120 and a["recharge_wh"] == 100
    assert b["charge_start"] == 1000 and b["day"] == 1


def test_future_solar_cannot_power_an_earlier_task():
    task = Activity(resident="A", activity="Morning task", watts=100, minutes=60, earliest=0, deadline=60, priority=3)
    outage = Outage(usable=0, reserve=0, inverter=1000, hours=2, external=[0] * 4 + [100] * 4, tasks=[task])
    assert schedule(outage, {}) == [None]
    with pytest.raises(ValueError, match="before later supply"):
        validate(outage, [dict(mode="full", slots=[0, 1, 2, 3])])
    later = task.model_copy(update=dict(earliest=60, deadline=120))
    assert schedule(outage.model_copy(update=dict(tasks=[later])), {})[0]["slots"] == [4, 5, 6, 7]


def test_source_surplus_can_charge_storage_but_respects_capacity():
    task = Activity(resident="A", activity="Night light", watts=100, minutes=60, earliest=60, deadline=120, priority=3)
    outage = Outage(usable=0, reserve=0, inverter=1000, hours=2, external=[200] * 4 + [0] * 4, storage_capacity=100, tasks=[task])
    plan = schedule(outage, {})
    assert plan[0] is not None
    trace = energy_trace(outage, validate(outage, plan))
    assert max(trace) == 100 and trace[-1] == 0
    no_storage = outage.model_copy(update=dict(storage_capacity=0))
    assert schedule(no_storage, {}) == [None]


def test_solar_fills_below_floor_before_battery_can_discharge():
    house, case = build(
        [item("Light", "A", 100, 60, 3, earliest=60, deadline=120)],
        initial_charge=40, depth=50, supply="hybrid", generator_watts=200,
        generator_minutes=60,
    )
    event = run_outages(house, case)[0]
    assert event["results"][0]["status"] == "full"
    assert event["charge_start"] == 400 and event["charge_end"] == 500
    assert max(event["charge_trace"]) == 600


def test_disconnected_appliance_and_no_backup_never_get_power():
    house, case = build([item("Iron", "A", 100, 60, 1, backup=False)])
    event = run_outages(house, case)[0]
    assert event["results"][0]["reason"] == "Not connected to backup power"
    house, case = build([item("Light", "A", 100, 60, 3)], supply="none")
    event = run_outages(house, case)[0]
    assert event["metrics"]["served"] == 0 and event["charge_start"] == 0


def test_generator_is_time_limited_and_fuel_cost_uses_running_time():
    house, case = build(
        [item("Light", "A", 100, 60, 3)], battery_wh=0, supply="generator",
        generator_watts=500, generator_start=60, generator_minutes=60,
        fuel_litres_hour=1.5, fuel_price=250.0,
    )
    event = run_outages(house, case)[0]
    assert event["results"][0]["slots"] == [4, 5, 6, 7]
    assert event["fuel_cost_rs"] == 375 and event["charge_end"] == 0
    assert event["charge_trace"] == [0] * 9


def test_solar_is_zero_at_night_and_batteryless_daylight_is_usable():
    house, case = build([item("Fan", "A", 100, 60, 2)], battery_wh=0, supply="solar", solar_watts=500)
    night = run_outages(house, case)[0]
    day = run_outages(house, case.model_copy(update=dict(start="11:00")))[0]
    assert not any(night["solar"]) and night["metrics"]["served"] == 0
    assert day["metrics"]["served"] == 1 and day["charge_end"] == 0


def test_continuous_appliance_expands_with_outage_duration():
    house, case = build([item("Fan", "A", 100, 60, 3, continuous=True)], battery_wh=200)
    normal = run_outages(house, case)[0]
    longer = run_outages(house, case.model_copy(update=dict(hours=3)))[0]
    assert len(normal["results"][0]["slots"]) == 8
    assert longer["metrics"]["served"] == 0


def test_calendar_rejects_overlap_and_reversed_days():
    _, case = build([item("Light", "A", 100, 60, 3)])
    for windows in [
        [dict(start="18:00", hours=2), dict(start="19:00", hours=1)],
        [dict(day=1, start="18:00", hours=1), dict(day=0, start="20:00", hours=1)],
    ]:
        with pytest.raises(ValidationError, match="time order"):
            Scenario(**{**case.model_dump(), "outages": windows})


def test_resident_play_uses_only_first_calendar_outage():
    house, case = build([item("Light", "A", 100, 60, 3)], outages=[dict(start="18:00", hours=1), dict(start="21:00", hours=2)])
    result = play(house.model_dump(), case.model_dump(), Play(home=1, scenario=1, person="A", others="rules"))
    assert len(result["results"]["rules"]) == len(result["results"]["you"]) == 1
    assert result["scenario"]["steps"] == 1


def test_half_hour_outage_and_short_grid_return():
    house, case = build(
        [item("Fan", "A", 100, 60, 3, continuous=True)], charger_watts=200,
        charge_efficiency=100, initial_charge=50,
        outages=[dict(start="18:15", hours=0.5), dict(start="19:00", hours=0.25)],
    )
    a, b = run_outages(house, case)
    assert a["load"] == [100, 100] and a["charge_end"] == 450
    assert a["grid_minutes"] == 15 and a["recharge_wh"] == 50
    assert b["load"] == [100] and b["charge_start"] == 500


def test_legacy_repeated_half_hour_outages_keep_clock_minutes():
    house, case = build([item("Light", "A", 100, 60, 3, continuous=True)], start="18:15", hours=0.5, steps=2, grid_hours=1)
    events = run_outages(house, case)
    assert [e["start"] for e in events] == ["18:15", "19:45"]


def test_batteryless_evening_solar_explains_why_nothing_can_run():
    house, case = build(
        [item("Light", "A", 40, 60, 3, continuous=True)],
        start="18:00", hours=4, battery_wh=0, supply="solar", solar_watts=1000,
    )
    event = run_outages(house, case)[0]
    assert event["metrics"]["served"] == 0
    assert "solar" in event["results"][0]["reason"].lower()
    assert "battery" in event["results"][0]["reason"].lower()
    assert event["supply_notice"]["code"] == "solar_without_storage_at_night"
    assert "18:00" in event["supply_notice"]["detail"]
    assert "07:00" in event["supply_notice"]["detail"]
    assert not any("Every possible request fits" in message for _, _, message in event["messages"])


@pytest.mark.parametrize("setup", [
    dict(start="11:00", battery_wh=0, supply="solar", solar_watts=1000),
    dict(start="18:00", battery_wh=1000, supply="solar", solar_watts=1000),
    dict(start="18:00", battery_wh=0, supply="hybrid", solar_watts=1000, generator_watts=500, generator_minutes=120),
])
def test_solar_notice_does_not_claim_power_is_missing_when_a_source_covers_it(setup):
    house, case = build([item("Light", "A", 40, 60, 3, continuous=True)], **setup)
    event = run_outages(house, case)[0]
    assert event["metrics"]["served"] == 1
    assert event["supply_notice"] is None


def test_solar_without_storage_explains_partial_daylight():
    house, case = build(
        [item("Light", "A", 40, 60, 3, continuous=True)],
        start="16:00", hours=3, battery_wh=0, supply="solar", solar_watts=1000,
    )
    event = run_outages(house, case)[0]
    assert event["supply_notice"]["code"] == "solar_without_storage_partial_daylight"
    assert "16:00–19:00" in event["supply_notice"]["detail"]


def test_zero_configured_solar_output_has_a_different_explanation():
    house, case = build(
        [item("Light", "A", 40, 60, 3)],
        start="11:00", battery_wh=0, supply="solar", solar_watts=0,
    )
    event = run_outages(house, case)[0]
    assert event["supply_notice"]["code"] == "solar_output_not_configured"
