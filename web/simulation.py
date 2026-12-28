"""Run an immutable outage scenario without giving the browser provider credentials."""

from dataclasses import dataclass
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from powerwise.residents import Resident, History, negotiate
from powerwise.crew_residents import ResidentCrew, crew_event
from powerwise.evidence import read_study
from powerwise.providers import live_allowed, live_provider


class Form(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid", strict=True)


class Device(Form):
    name: str = Field(min_length=1, max_length=24)
    device: str = Field(min_length=1, max_length=32)
    watts: int = Field(ge=1, le=10000)
    minimum: int = Field(ge=15, le=60, multiple_of=15)
    earliest: int = Field(ge=0, le=60, multiple_of=15)
    deadline: int = Field(ge=60, le=120, multiple_of=15)
    essential: bool = False


class Household(Form):
    name: str = Field(min_length=1, max_length=60)
    people: list[Device] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def validate_people(self):
        names = [p.name.casefold() for p in self.people]
        if len(set(names)) != len(names) or set(names) & {"scheduler", "mediator"}:
            raise ValueError("Use distinct names other than Mediator and Scheduler.")
        if any(p.deadline - p.earliest < 60 for p in self.people):
            raise ValueError("Allow a full hour between earliest start and deadline.")
        return self


class Scenario(Form):
    name: str = Field(min_length=1, max_length=60)
    wh: int = Field(ge=0, le=100000)
    reserve: int = Field(ge=0, le=100000)
    watts: int = Field(ge=1, le=100000)
    steps: int = Field(ge=1, le=12)
    policy: Literal["memory", "counter", "direct", "once", "informed", "refill"]
    study: bool = True


class Request(Form):
    home: int
    scenario: int
    engine: Literal["rules", "crew", "both", "live"]


@dataclass(frozen=True)
class ApplianceResident(Resident):
    watts: int = 100


def simulate(home, scenario, engine):
    if engine == "live" and not live_allowed():
        raise ValueError(
            "Provider disabled. Use offline preview or the recorded study."
        )
    house = Household.model_validate(home)
    case = Scenario.model_validate(scenario)
    if case.reserve > case.wh:
        raise ValueError("Reserve exceeds battery capacity.")
    if case.study and any(p.watts != 100 for p in house.people):
        raise ValueError(
            "Study mode requires 100 W appliances. Choose household mode for custom loads."
        )
    if engine != "rules" and case.policy not in ("counter", "memory"):
        raise ValueError("CrewAI requires counteroffers with or without memory.")
    people = [
        ApplianceResident(
            p.name,
            p.minimum // 15,
            p.earliest // 15,
            p.deadline // 15,
            p.essential,
            p.watts,
        )
        for p in house.people
    ]
    wh = case.wh - case.reserve
    provider = live_provider() if engine == "live" else None
    results = {}
    for model in ["rules", "crew"] if engine in ("both", "live") else [engine]:
        # A non-null backend bypasses client construction, including when a project key exists.
        crew = (
            ResidentCrew(people, provider=provider)
            if provider and model == "crew"
            else ResidentCrew(people, backend="preview")
            if model == "crew"
            else None
        )
        history = [History() for _ in people]
        results[model] = []
        for _ in range(case.steps):
            if crew:
                event = crew_event(
                    people, history, wh, case.watts, case.policy == "memory", crew
                )
            else:
                event = negotiate(people, history, wh, case.watts, case.policy)
            history = event.pop("next_state")
            results[model].append(event)
    return dict(
        home=home,
        scenario=scenario,
        results=results,
        source="live" if engine == "live" else "offline",
        model=provider.label if provider else None,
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
