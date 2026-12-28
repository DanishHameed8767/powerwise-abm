"""Physical limits, battery carry-over and concessions in the realistic household."""

import pytest
from powerwise.household import available_wh, run_outages
from web.simulation import Household, Scenario, example


def build(appliances, **case):
    house = Household(name="H", people=[dict(name="A"), dict(name="B")], appliances=appliances)
    base = dict(
        name="S", start="18:00", hours=2, steps=1, battery_wh=1000, depth=100,
        efficiency=100, reserve_wh=0, recharge_wh=0, inverter=1000, surge=5000,
    )
    return house, Scenario(**{**base, **case})


def item(name, owner, watts, minutes, priority, **more):
    return dict(name=name, owner=owner, watts=watts, minutes=minutes, priority=priority, **more)


def refuse(person, facts):
    return [], ""


@pytest.mark.parametrize("decide", [None, refuse])
def test_every_limit_holds_across_outages(decide):
    house, case = example()
    events = run_outages(house, case, decide) if decide else run_outages(house, case)
    charge = case.battery_wh
    for event in events:
        assert event["charge_start"] == pytest.approx(charge, abs=1)
        assert event["available_wh"] == available_wh(case, event["charge_start"]) or abs(
            event["available_wh"] - available_wh(case, event["charge_start"])
        ) <= 1
        load, extra = [0] * 16, [0] * 16
        for a, r in zip(house.appliances, event["results"]):
            minutes = 15 * len(r["slots"])
            if not r["slots"]:
                assert r["status"] in ("deferred", "impossible")
                continue
            assert minutes == (a.shorter if r["status"] == "short" else a.minutes)
            assert r["watts"] == (a.eco_watts if r["status"] == "eco" else a.watts)
            assert r["slots"][0] * 15 >= a.earliest
            assert (r["slots"][-1] + 1) * 15 <= a.deadline
            if not a.interruptible:
                assert r["slots"][-1] - r["slots"][0] + 1 == len(r["slots"])
            for t in r["slots"]:
                load[t] += r["watts"]
                extra[t] = max(extra[t], a.surge - a.watts if a.surge else 0)
        assert load == event["load"]
        assert max(load) <= case.inverter
        assert max(map(sum, zip(load, extra))) <= case.surge
        assert sum(load) / 4 <= event["available_wh"]
        assert event["charge_end"] >= case.battery_wh * (100 - case.depth) / 100 - 1
        charge = min(case.battery_wh, event["charge_end"] + case.recharge_wh)


def test_concessions_are_only_used_with_consent():
    house, case = example()
    owned = [i for i, a in enumerate(house.appliances) if a.owner != "Shared"]
    for event in run_outages(house, case, refuse):
        assert not {event["results"][i]["status"] for i in owned} & {"short", "eco"}


def test_critical_first_then_flexible_concession():
    house, case = build(
        [
            item("TV", "A", 100, 120, 1, shorter=60),
            item("Laptop", "B", 100, 60, 3),
        ],
        battery_wh=200,
    )
    event = run_outages(house, case)[0]
    assert [r["status"] for r in event["results"]] == ["short", "full"]
    assert event["rounds"] == 1


def test_no_conflict_asks_nobody():
    house, case = build([item("TV", "A", 100, 60, 1, shorter=30)])

    def fail(*_):
        pytest.fail("unexpected question")

    assert run_outages(house, case, fail)[0]["metrics"]["served"] == 1


def test_surge_blocks_a_motor_that_normal_power_allows():
    pump = [item("Pump", "A", 700, 15, 2, surge=2000)]
    house, case = build(pump, surge=1500)
    assert run_outages(house, case)[0]["results"][0]["status"] == "impossible"
    house, case = build(pump, surge=2000)
    assert run_outages(house, case)[0]["results"][0]["status"] == "full"


def test_losses_reserve_and_recharge():
    lamp = [item("Lamp", "A", 100, 60, 2)]
    house, case = build(lamp, battery_wh=1000, depth=50, efficiency=80, reserve_wh=50, steps=2, recharge_wh=25)
    first, second = run_outages(house, case)
    assert first["available_wh"] == 350
    assert (first["charge_start"], first["charge_end"]) == (1000, 875)
    assert second["charge_start"] == 900 and second["available_wh"] == 270


def test_refused_resident_is_favoured_next_time():
    both = [item("Fan", "A", 100, 60, 1), item("Fan", "B", 100, 60, 1)]
    settings = dict(battery_wh=100, recharge_wh=100, steps=2)

    def winners(**more):
        house, case = build(both, **settings, **more)
        return [[bool(r["slots"]) for r in e["results"]] for e in run_outages(house, case)]

    assert winners(fairness=True) == [[True, False], [False, True]]
    assert winners(fairness=False) == [[True, False], [True, False]]


def test_unknown_concession_is_rejected():
    house, case = build([item("TV", "A", 100, 120, 1, shorter=60)], battery_wh=100)
    with pytest.raises(ValueError, match="invalid concession"):
        run_outages(house, case, lambda *_: (["9-short"], ""))


def test_large_home_still_gets_a_plan():
    """This size cannot be proven optimal in every comfort step."""
    house, case = example()
    home = house.model_dump()
    home["people"] += [dict(name="E", role=""), dict(name="F", role="")]
    home["appliances"] += [
        item(f"X{i}", "EF"[i % 2], 60 + 35 * i, 90 + 30 * i, 1 + i % 3, shorter=45, eco_watts=30 + i, interruptible=bool(i % 2))
        for i in range(4)
    ]
    big = Scenario(**{**case.model_dump(), "hours": 12, "battery_wh": 5000, "steps": 1})
    event = run_outages(Household(**home), big)[0]
    assert event["metrics"]["critical_served"] == event["metrics"]["critical"]


def test_replay_frames_match_the_messages_and_final_plan():
    house, case = example()
    for event in run_outages(house, case):
        assert len(event["frames"]) == len(event["messages"])
        final = [r["status"] if r["slots"] else None for r in event["results"]]
        assert event["frames"][-1]["plan"] == final
