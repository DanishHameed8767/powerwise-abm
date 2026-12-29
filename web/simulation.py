"""Household inputs and saved runs. The browser never receives provider credentials."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from powerwise.evidence import read_study
from powerwise.household import SHARED, Pause, rule_decide, run_outages
from powerwise.providers import live_allowed, live_provider

RESERVED = {"mediator", "scheduler", "battery", SHARED.casefold()}


class Form(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid", strict=True)


class Person(Form):
    name: str = Field(min_length=1, max_length=24)
    role: str = Field(default="", max_length=80)


class Appliance(Form):
    name: str = Field(min_length=1, max_length=32)
    owner: str = Field(min_length=1, max_length=24)
    watts: int = Field(ge=1, le=10000)
    minutes: int = Field(ge=15, le=720, multiple_of=15)
    priority: int = Field(ge=1, le=3)
    earliest: int = Field(default=0, ge=0, le=705, multiple_of=15)
    deadline: int = Field(default=720, ge=15, le=720, multiple_of=15)
    interruptible: bool = False
    # Zero means the resident has no such alternative.
    shorter: int = Field(default=0, ge=0, le=705, multiple_of=15)
    eco_watts: int = Field(default=0, ge=0, le=10000)
    surge: int = Field(default=0, ge=0, le=30000)
    backup: bool = True
    continuous: bool = False

    @model_validator(mode="after")
    def consistent(self):
        if self.deadline - self.earliest < self.minutes:
            raise ValueError(f"{self.name}: the time window is shorter than the running time.")
        if self.shorter >= self.minutes:
            raise ValueError(f"{self.name}: the shortest useful time must be below the full time.")
        if self.eco_watts >= self.watts:
            raise ValueError(f"{self.name}: the low setting must use less power.")
        if self.surge and self.surge < self.watts:
            raise ValueError(f"{self.name}: the start-up surge cannot be below the running power.")
        return self


class Household(Form):
    name: str = Field(min_length=1, max_length=60)
    city: str = Field(default="", max_length=60)
    people: list[Person] = Field(min_length=1, max_length=12)
    appliances: list[Appliance] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def consistent(self):
        names = [p.name.casefold() for p in self.people]
        if len(set(names)) != len(names) or set(names) & RESERVED:
            raise ValueError(
                "Give residents distinct names other than Mediator, Scheduler, Battery and Shared."
            )
        owners = {p.name for p in self.people} | {SHARED}
        for a in self.appliances:
            if a.owner not in owners:
                raise ValueError(f"{a.name}: choose a resident or Shared as the owner.")
        labels = [(a.owner, a.name.casefold()) for a in self.appliances]
        if len(set(labels)) != len(labels):
            raise ValueError("Give each owner's appliances distinct names.")
        return self


class OutageWindow(Form):
    day: int = Field(default=0, ge=0, le=6)
    start: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    hours: int | float = Field(ge=0.25, le=12, multiple_of=0.25)

    @property
    def minute(self):
        hour, minute = map(int, self.start.split(":"))
        return self.day * 1440 + hour * 60 + minute


class Scenario(Form):
    name: str = Field(min_length=1, max_length=60)
    start: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    hours: int | float = Field(ge=0.25, le=12, multiple_of=0.25)
    steps: int = Field(ge=1, le=12)
    battery_wh: int = Field(ge=0, le=100000)
    depth: int = Field(ge=10, le=100)
    efficiency: int = Field(ge=50, le=100)
    reserve_wh: int = Field(ge=0, le=100000)
    recharge_wh: int = Field(ge=0, le=100000)
    inverter: int = Field(ge=1, le=100000)
    surge: int = Field(ge=1, le=300000)
    fairness: bool = True
    initial_charge: int = Field(default=100, ge=0, le=100)
    supply: Literal["ups", "solar", "generator", "hybrid", "none"] = "ups"
    charger_watts: int | None = Field(default=None, ge=0, le=20000)
    charge_efficiency: int = Field(default=90, ge=50, le=100)
    grid_hours: int = Field(default=4, ge=0, le=48)
    outages: list[OutageWindow] = Field(default=[], max_length=12)
    solar_watts: int = Field(default=0, ge=0, le=100000)
    solar_start: int = Field(default=7, ge=0, le=23)
    solar_end: int = Field(default=17, ge=1, le=24)
    generator_watts: int = Field(default=0, ge=0, le=100000)
    generator_start: int = Field(default=0, ge=0, le=705, multiple_of=15)
    generator_minutes: int = Field(default=0, ge=0, le=720, multiple_of=15)
    fuel_litres_hour: float = Field(default=0.0, ge=0, le=100)
    fuel_price: float = Field(default=0.0, ge=0, le=10000)

    @model_validator(mode="after")
    def consistent(self):
        if self.surge < self.inverter:
            raise ValueError("The surge limit cannot be below the continuous limit.")
        if self.solar_end <= self.solar_start:
            raise ValueError("Solar daylight must end after it starts.")
        if self.outages:
            for previous, following in zip(self.outages, self.outages[1:]):
                if following.minute < previous.minute + previous.hours * 60:
                    raise ValueError("List outages in time order without overlapping times.")
            self.start = self.outages[0].start
            self.hours = self.outages[0].hours
            self.steps = len(self.outages)
        return self


class Bill(Form):
    home: int = Field(gt=0)
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    units: float = Field(ge=0, le=1000000)
    total_rs: float = Field(ge=0, le=100000000)
    note: str = Field(default="", max_length=240)


class Preview(Form):
    home: int
    scenario: int
    extra_hours: int = Field(default=1, ge=1, le=4)


class Request(Form):
    home: int
    scenario: int
    engine: Literal["rules", "live"]


class Words(Form):
    home: int
    scenario: int
    person: str = Field(min_length=1, max_length=24)
    text: str = Field(min_length=3, max_length=400)


class Decision(Form):
    person: str = Field(min_length=1, max_length=24)
    accept: list[str] = Field(max_length=32)
    reason: str = Field(default="", max_length=240)
    tokens: int = Field(default=0, ge=0)


class Play(Form):
    home: int
    scenario: int
    person: str = Field(min_length=1, max_length=24)
    others: Literal["rules", "live"]
    decisions: list[Decision] = Field(default=[], max_length=12)


def example():
    """Typical nameplate values. Replace them with the labels on real appliances."""

    def item(name, owner, watts, minutes, priority, **more):
        return dict(
            name=name, owner=owner, watts=watts, minutes=minutes, priority=priority, **more
        )

    home = Household(
        name="Hameed household",
        people=[
            dict(name="Sara", role="University student with an exam tomorrow"),
            dict(name="Ahmed", role="Works from home with evening calls"),
            dict(name="Zoya", role="School student, homework is done"),
            dict(name="Ali", role="Handles the laundry and ironing"),
        ],
        appliances=[
            item("Wi-Fi router", SHARED, 10, 240, 3),
            item("LED lights", SHARED, 40, 240, 3, eco_watts=20),
            item("Fridge", SHARED, 150, 120, 2, shorter=60, interruptible=True, surge=600),
            item("Water pump", SHARED, 750, 15, 2, surge=1800),
            item("Exam laptop", "Sara", 65, 120, 3, deadline=180, shorter=90),
            item("Fan", "Sara", 75, 240, 2, eco_watts=40),
            item("Work laptop", "Ahmed", 65, 180, 2, shorter=120),
            item("Fan", "Ahmed", 75, 240, 2, eco_watts=40),
            item("TV", "Zoya", 100, 120, 1, shorter=60, interruptible=True),
            item("Tablet charger", "Zoya", 20, 90, 1, interruptible=True),
            item("Washing machine", "Ali", 400, 60, 1, shorter=30, surge=900),
            item("Iron", "Ali", 1000, 15, 1),
        ],
    )
    scenario = Scenario(
        name="Evening load-shedding",
        start="18:00",
        hours=4,
        steps=3,
        battery_wh=3600,
        depth=50,
        efficiency=85,
        reserve_wh=0,
        recharge_wh=1200,
        inverter=1200,
        surge=2400,
    )
    return home, scenario


def simulate(home, scenario, engine):
    if engine == "live" and not live_allowed():
        raise ValueError("Live AI is disabled. Use the rules or a saved run.")
    house = Household.model_validate(home)
    case = Scenario.model_validate(scenario)
    provider = live_provider() if engine == "live" else None
    results = {"rules": run_outages(house, case)}
    if provider:
        from powerwise.crew_residents import HouseholdCrew

        results["crew"] = run_outages(
            house, case, crew=HouseholdCrew(house.people, provider=provider)
        )
    return dict(
        mode="household",
        home=house.model_dump(),
        scenario=case.model_dump(),
        results=results,
        source="live" if provider else "offline",
        model=provider.label if provider else None,
    )


def understand(home, scenario, person, text):
    from powerwise.assistant import interpret

    if not live_allowed():
        raise ValueError("Live AI is disabled. Edit the household form instead.")
    house = Household.model_validate(home).model_dump()
    case = Scenario.model_validate(scenario).model_dump()
    if person not in [p["name"] for p in house["people"]]:
        raise ValueError("Choose a resident of this household.")
    result = interpret(house, case, person, text, live_provider())
    for change in result["changes"]:
        Appliance.model_validate(change["after"])
    return result


def play(home, scenario, request):
    """Advance one outage until the person must decide, or return the finished run.

    Earlier decisions come back with each request, so AI residents are never asked twice.
    """
    if request.others == "live" and not live_allowed():
        raise ValueError("Live AI is disabled. Let the others follow fixed rules.")
    house = Household.model_validate(home)
    case = Scenario.model_validate(dict(scenario, steps=1, outages=scenario.get("outages", [])[:1]))
    names = [p.name for p in house.people]
    if request.person not in names:
        raise ValueError("Choose a resident of this household.")
    provider = live_provider() if request.others == "live" else None
    log, used, crew = list(request.decisions), 0, None

    def decide(number, facts):
        nonlocal used, crew
        name = names[number]
        human = name == request.person
        if not human and not provider:
            return rule_decide(number, facts)
        if used == len(log):
            if human:
                raise Pause(number, facts)
            if crew is None:
                from powerwise.crew_residents import HouseholdCrew

                crew = HouseholdCrew(house.people, provider=provider)
            before = crew.tokens
            accept, reason = crew.decide(number, facts)
            log.append(
                Decision(person=name, accept=accept, reason=reason, tokens=crew.tokens - before)
            )
        entry = log[used]
        if entry.person != name:
            raise ValueError("The decisions are out of order. Start the game again.")
        used += 1
        return entry.accept, entry.reason

    try:
        events = run_outages(house, case, decide)
    except Pause as pause:
        return dict(
            waiting=True,
            facts=pause.facts,
            messages=pause.messages,
            decisions=[d.model_dump() for d in log],
        )
    ai = [d for d in log if d.person != request.person]
    events[0].update(calls=len(ai), tokens=sum(d.tokens for d in ai))
    return dict(
        mode="household",
        home=house.model_dump(),
        scenario=case.model_dump(),
        results={"rules": run_outages(house, case), "you": events},
        source="live" if provider else "offline",
        model=provider.label if provider else None,
        player=request.person,
        asked=any(d.person == request.person for d in log),
    )


def archive(seed, verify=False):
    row = next(item for item in read_study() if item["seed"] == seed)
    if verify:
        from powerwise.evidence import replay_tasks

        replay_tasks(row)
    people = [dict(**p, device="Study device", watts=100) for p in row["people"]]
    for p in people:
        for key in ("earliest", "deadline", "minimum"):
            p[key] *= 15
    return dict(
        home=dict(name=f"Study household {seed}", people=people),
        scenario=dict(
            name="Matched experiment",
            wh=row["wh"],
            reserve=0,
            watts=row["watts"],
            steps=1,
            policy="counter",
            study=True,
        ),
        source="recorded",
        results=row["result"],
    )
