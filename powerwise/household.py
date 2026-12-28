"""Realistic outage: many appliances, one battery, and residents who may concede.

Both resident types share this protocol. Only `decide` differs. The scheduler
in powerwise.scheduler has the final say on energy, power and time windows.
"""

import math
import time

from powerwise.scheduler import Activity, Outage, options, schedule, update, validate

SHARED = "Shared"
PRIORITIES = {3: "critical", 2: "important", 1: "flexible"}
ROUNDS = 2


class Pause(Exception):
    """A person must decide before the negotiation can continue."""

    def __init__(self, person, facts):
        super().__init__("Waiting for a decision")
        self.person, self.facts = person, facts
        self.messages = []


def battery_floor(case):
    """Stored energy that must stay in the battery to protect its life."""
    return case.battery_wh * (100 - case.depth) / 100


def available_wh(case, charge):
    """Energy that can reach appliances after inverter losses and the reserve."""
    usable = (charge - battery_floor(case)) * case.efficiency / 100
    return max(0, math.floor(usable + 1e-6) - case.reserve_wh)


def to_outage(house, case, charge):
    return Outage(
        usable=available_wh(case, charge),
        reserve=0,
        inverter=case.inverter,
        surge=case.surge,
        hours=case.hours,
        tasks=[
            Activity(
                resident=a.owner,
                activity=a.name,
                watts=a.watts,
                minutes=a.minutes,
                earliest=a.earliest,
                deadline=a.deadline,
                priority=a.priority,
                interruptible=a.interruptible,
                shorter=a.shorter,
                eco_watts=a.eco_watts,
                surge=a.surge,
            )
            for a in house.appliances
        ],
    )


def describe(task, mode):
    if mode == "short":
        return f"{task.activity} for {task.shorter} instead of {task.minutes} min"
    return f"{task.activity} at {task.eco_watts} instead of {task.watts} W"


def listing(items):
    items = list(items)
    return " and ".join([", ".join(items[:-1]), items[-1]] if items[1:] else items)


def rule_decide(person, facts):
    """Give up convenience first. Touch critical needs only when they would fail."""
    accept = [
        o["id"]
        for o in facts["options"]
        if o["priority"] == "flexible"
        or facts["round"] == 2
        and (o["priority"] == "important" or not o["currently_scheduled"])
    ]
    return accept, ""


def negotiate(house, outage, ledger, decide, fairness=True):
    """Return the plan after at most two rounds of concessions."""
    past = ledger if fairness else {}
    tasks = outage.tasks
    feasible = options(outage)
    eligible = [i for i, modes in enumerate(feasible) if modes]
    names = [p.name for p in house.people]
    messages, frames, replies, allowed = [], [], [], set()
    demand = sum(t.watts * t.minutes for t in tasks) / 60

    def say(turn, who, line):
        messages.append((turn, who, line))
        # The provisional plan behind each message, so a replay can show it changing.
        frames.append(
            dict(plan=[p and p["mode"] for p in plan], offers=sorted(allowed))
        )

    def unmet():
        return [i for i in eligible if not plan[i]]

    def request(i):
        owner = tasks[i].resident
        return f"{tasks[i].activity} ({owner})"

    notes = []
    plan = schedule(outage, past, set(), notes=notes)
    say(
        1,
        "Mediator",
        f"The power is out for {outage.hours} h. {outage.budget} Wh available, {demand:g} Wh requested.",
    )
    impossible = [request(i) for i in range(len(tasks)) if not feasible[i]]
    if impossible:
        say(1, "Mediator", f"Cannot run in this outage: {listing(impossible)}.")
    turn = 1
    if not unmet():
        say(1, "Mediator", "Every possible request fits. No one needs to give anything up.")
    for turn in range(1, ROUNDS + 1):
        waiting = unmet()
        remaining = {
            (i, mode)
            for i in eligible
            for mode in feasible[i]
            if mode != "full" and (i, mode) not in allowed
        }
        if not waiting or not remaining:
            turn = max(1, turn - 1)
            break
        say(
            turn,
            "Mediator",
            f"Not enough power for {listing(map(request, waiting))}. Who can shorten or lower something?",
        )
        # Nobody owns shared appliances, so one fixed house rule covers both resident types.
        house_offer = sorted(
            (i, mode)
            for i, mode in remaining
            if tasks[i].resident == SHARED
            and (tasks[i].priority < 3 or turn == ROUNDS)
        )
        if house_offer:
            allowed.update(house_offer)
            say(
                turn,
                "Mediator",
                f"For the house I can run {listing(describe(tasks[i], m) for i, m in house_offer)}.",
            )
        for number, name in enumerate(names):
            own = sorted((i, m) for i, m in remaining if tasks[i].resident == name)
            if not own:
                continue
            by_id = {f"{i + 1}-{mode}": (i, mode) for i, mode in own}
            requested, completed, streak = ledger.get(name, [0, 0, 0])
            facts = dict(
                round=turn,
                last_round=turn == ROUNDS,
                you=f"Resident {number + 1}",
                your_situation=house.people[number].role,
                energy_wh=outage.budget,
                requested_wh=round(demand),
                without_power=[
                    dict(
                        owner=SHARED
                        if tasks[i].resident == SHARED
                        else f"Resident {names.index(tasks[i].resident) + 1}",
                        appliance=tasks[i].activity,
                        priority=PRIORITIES[tasks[i].priority],
                    )
                    for i in waiting
                ],
                earlier_replies=list(replies),
                your_history=dict(
                    requests=requested, served=completed, refusals_in_a_row=streak
                ),
                options=[
                    dict(
                        id=key,
                        change=describe(tasks[i], mode),
                        priority=PRIORITIES[tasks[i].priority],
                        currently_scheduled=bool(plan[i]),
                    )
                    for key, (i, mode) in by_id.items()
                ],
            )
            try:
                accept, reason = decide(number, facts)
            except Pause as pause:
                pause.messages = messages
                raise
            if not set(accept) <= set(by_id):
                raise ValueError(f"{name} gave an invalid concession. Run discarded.")
            chosen = [by_id[key] for key in by_id if key in accept]
            allowed.update(chosen)
            offers = [describe(tasks[i], mode) for i, mode in chosen]
            replies.append(
                dict(resident=f"Resident {number + 1}", round=turn, offers=offers)
            )
            line = (
                f"I can run {listing(offers)}."
                if offers
                else "I would rather not change anything."
            )
            say(turn, name, line + (" · " + reason if reason else ""))
        notes = []
        plan = schedule(outage, past, allowed, notes=notes)
        say(
            turn,
            "Scheduler",
            f"{sum(map(bool, plan))} of {len(eligible)} possible requests now fit.",
        )
    load = validate(outage, plan)
    if unmet():
        say(turn, "Mediator", f"Still without power: {listing(map(request, unmet()))}.")
    results = []
    for modes, slot_plan in zip(feasible, plan, strict=True):
        if slot_plan:
            watts, _ = modes[slot_plan["mode"]]
            results.append(dict(status=slot_plan["mode"], watts=watts, slots=slot_plan["slots"]))
        else:
            results.append(
                dict(status="deferred" if modes else "impossible", watts=0, slots=[])
            )
    say(
        turn,
        "Scheduler",
        f"Plan ready. {sum(load) / 4:g} of {outage.budget} Wh used, {max(load)} W at the peak.",
    )
    return dict(
        messages=messages,
        frames=frames,
        results=results,
        load=load,
        ledger=update(ledger, outage, plan),
        rounds=max((r["round"] for r in replies), default=0),
        replies=replies,
        approximate=bool(set(notes) - {"early starts"}),
        metrics=measure(house, outage, results, load),
    )


def measure(house, outage, results, load):
    """Impossible requests count against service: the family still went without."""
    ran = [bool(r["slots"]) for r in results]
    critical = [ok for ok, t in zip(ran, outage.tasks) if t.priority == 3]
    rates = []
    for person in house.people:
        own = [ok for ok, t in zip(ran, outage.tasks) if t.resident == person.name]
        if own:
            rates.append(sum(own) / len(own))
    squares = sum(x * x for x in rates)
    return dict(
        requests=len(ran),
        served=sum(ran),
        full=sum(r["status"] == "full" for r in results),
        critical=len(critical),
        critical_served=sum(critical),
        lowest_resident=round(min(rates), 3) if rates else None,
        fairness=round(sum(rates) ** 2 / (len(rates) * squares), 3) if squares else None,
        energy_wh=sum(load) / 4,
        peak_w=max(load),
    )


def run_outages(house, case, decide=rule_decide, crew=None):
    """Battery charge and service history carry over from one outage to the next."""
    charge = float(case.battery_wh)
    ledger, events = {}, []
    for _ in range(case.steps):
        started = time.perf_counter()
        calls, tokens = (crew.calls, crew.tokens) if crew else (0, 0)
        outage = to_outage(house, case, charge)
        event = negotiate(
            house, outage, ledger, crew.decide if crew else decide, case.fairness
        )
        ledger = event["ledger"]
        after = charge - event["metrics"]["energy_wh"] * 100 / case.efficiency
        event.update(
            available_wh=outage.budget,
            charge_start=round(charge),
            charge_end=round(after),
            calls=crew.calls - calls if crew else 0,
            tokens=crew.tokens - tokens if crew else 0,
            seconds=round(time.perf_counter() - started, 2),
        )
        events.append(event)
        charge = min(case.battery_wh, after + case.recharge_wh)
    return events
