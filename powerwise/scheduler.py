"""Validate inputs and allocate power in 15-minute slots."""

from functools import lru_cache
from pydantic import BaseModel, Field, model_validator
from ortools.sat.python import cp_model


class Activity(BaseModel):
    resident: str = Field(min_length=1)
    activity: str = Field(min_length=1)
    watts: int = Field(gt=0, le=100000)
    minutes: int = Field(gt=0, le=1440)
    earliest: int = Field(ge=0)
    deadline: int = Field(le=1440)
    priority: int = Field(ge=1, le=3)
    interruptible: bool = False
    shorter: int = 0
    eco_watts: int = 0
    approval: bool = True
    surge: int = 0  # Start-up watts of a motor. Zero means no surge.
    backup: bool = True

    @model_validator(mode="after")
    def check(self):
        if (
            not self.resident.strip()
            or not self.activity.strip()
            or self.earliest >= self.deadline
        ):
            raise ValueError("Check names and time window")
        if any(
            v % 15 for v in [self.minutes, self.earliest, self.deadline, self.shorter]
        ):
            raise ValueError("Use 15 minute increments")
        if not 0 <= self.shorter < self.minutes or not 0 <= self.eco_watts < self.watts:
            raise ValueError("Alternative must reduce duration or power")
        return self


class Outage(BaseModel):
    usable: int = Field(ge=0, le=1000000)
    reserve: int = Field(ge=0)
    inverter: int = Field(gt=0)
    hours: int | float = Field(ge=0.25, le=24, multiple_of=0.25)
    surge: int = 0  # Momentary inverter limit. Zero disables the check.
    tasks: list[Activity] = Field(min_length=1, max_length=30)
    external: list[int] = Field(default=[])
    storage_capacity: int = Field(default=0, ge=0)
    storage_deficit: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def sources(self):
        if self.external and (len(self.external) != 4 * self.hours or any(w < 0 for w in self.external)):
            raise ValueError("Supply needs one non-negative wattage for every 15-minute slot.")
        if self.external and self.storage_capacity < self.stored:
            raise ValueError("Storage capacity cannot be below the initial energy.")
        return self

    @property
    def stored(self):
        return max(0, self.usable - self.reserve)

    @property
    def budget(self):
        return self.stored + sum(self.external) // 4


def extra_surge(request):
    return max(0, request.surge - request.watts)


@lru_cache(maxsize=512)
def variants(raw, hours, inverter, budget, surge=0):
    request = Activity.model_validate_json(raw)
    result = {}
    if not request.backup:
        return result
    for name, w, m in [
        ("full", request.watts, request.minutes),
        ("short", request.watts, request.shorter),
        ("eco", request.eco_watts, request.minutes),
    ]:
        if (
            w
            and m
            and w <= inverter
            and (not surge or w + extra_surge(request) <= surge)
            and w * m <= 60 * budget
            and request.earliest + m <= min(hours * 60, request.deadline)
        ):
            result[name] = (w, m // 15)
    return result


def options(outage):
    return [
        variants(
            request.model_dump_json(),
            outage.hours,
            outage.inverter,
            outage.budget,
            outage.surge,
        )
        for request in outage.tasks
    ]


def update(history, outage, plan):
    # Ledger values: eligible requests, completions, current denial streak.
    new = {k: list(v) for k, v in history.items()}
    for request, variants_for_request, allocation in zip(
        outage.tasks, options(outage), plan, strict=True
    ):
        if variants_for_request:
            v = new.setdefault(request.resident, [0, 0, 0])
            v[0] += 1
            v[1] += bool(allocation)
            v[2] = 0 if allocation else v[2] + 1
    return new


def energy_trace(outage, load):
    """AC-equivalent storage after every slot, including curtailed source surplus.

    Negative storage represents charge below the protected floor. Sources must
    fill that deficit before the battery may discharge. Quarter-Wh units keep
    this calculation identical to the integer solver's energy constraints.
    """
    state = 4 * (outage.stored - outage.storage_deficit)
    trace = [state / 4]
    cap = 4 * outage.storage_capacity
    for demand, supply in zip(load, outage.external, strict=True):
        next_state = min(cap, state + supply - demand)
        if demand > supply and next_state < 0:
            raise ValueError("Battery depleted before later supply arrives")
        state = next_state
        trace.append(state / 4)
    return trace


def validate(outage, plan):
    load = [0] * int(4 * outage.hours)
    extra = [0] * len(load)
    for request, variants_for_request, allocation in zip(
        outage.tasks, options(outage), plan, strict=True
    ):
        if not allocation:
            continue
        w, n = variants_for_request[allocation["mode"]]
        slots = allocation["slots"]
        if (
            len(set(slots)) != n
            or len(slots) != n
            or min(slots) * 15 < request.earliest
            or (max(slots) + 1) * 15 > request.deadline
            or (not request.interruptible and max(slots) - min(slots) + 1 != n)
        ):
            raise ValueError("Invalid schedule")
        for t in slots:
            load[t] += w
            extra[t] = max(extra[t], extra_surge(request))
    if max(load) > outage.inverter or sum(load) > 4 * outage.budget:
        raise ValueError("Physical limit exceeded")
    if outage.surge and max(map(sum, zip(load, extra))) > outage.surge:
        raise ValueError("Surge limit exceeded")
    if outage.external:
        energy_trace(outage, load)
    return load


def schedule(outage, history, allowed=None, fixed=False, notes=None):
    """Return one allocation or None per request, preserving input order.

    With allowed=None only original modes are selectable. A set adds authorized
    (request index, mode) pairs. An empty history disables the fairness objective.
    Passing a notes list accepts the best plan found when only the comfort steps
    (full sessions, order, early starts) cannot be proven optimal, and records them.
    """
    model = cp_model.CpModel()
    loads = [[] for _ in range(int(4 * outage.hours))]
    choices = []
    active = []
    originals = []
    for i, (request, variants_for_request) in enumerate(
        zip(outage.tasks, options(outage))
    ):
        modes = {}
        for name, (w, n) in variants_for_request.items():
            if name != "full" and (allowed is None or (i, name) not in allowed):
                continue
            selected = model.NewBoolVar(f"{i}{name}")
            window = range(
                request.earliest // 15, min(request.deadline // 15, len(loads))
            )
            flags = {t: model.NewBoolVar("on") for t in window}
            model.Add(sum(flags.values()) == n * selected)
            for t, x in flags.items():
                loads[t].append(w * x)
            if not request.interruptible:
                starts = {
                    t: model.NewBoolVar("start") for t in window if t + n <= window.stop
                }
                model.Add(sum(starts.values()) == selected)
                for t, x in flags.items():
                    model.Add(x == sum(v for s, v in starts.items() if s <= t < s + n))
            modes[name] = (selected, flags)
            if name == "full":
                originals.append(selected)
        y = model.NewBoolVar("served")
        model.Add(y == sum(x for x, _ in modes.values()))
        active.append(y)
        choices.append(modes)
    for row in loads:
        model.Add(sum(row) <= outage.inverter)
    if outage.surge:
        # Motors may restart at any time in a slot, but the inverter starts them one by one.
        for request, modes in zip(outage.tasks, choices):
            if extra_surge(request):
                for t, row in enumerate(loads):
                    on = [flags[t] for _, flags in modes.values() if t in flags]
                    if on:
                        model.Add(
                            sum(row) + extra_surge(request) * sum(on) <= outage.surge
                        )
    # Each slot lasts 1/4 hour. Scaling the Wh budget keeps coefficients integral.
    model.Add(sum(map(sum, loads)) <= 4 * outage.budget)
    if outage.external:
        initial = 4 * (outage.stored - outage.storage_deficit)
        capacity = 4 * outage.storage_capacity
        states = [model.NewIntVar(min(0, initial), capacity, f"energy-{t}") for t in range(len(loads) + 1)]
        model.Add(states[0] == initial)
        for t, row in enumerate(loads):
            supply = outage.external[t]
            model.AddMinEquality(states[t + 1], [capacity, states[t] + supply - sum(row)])
            discharging = model.NewBoolVar(f"discharge-{t}")
            model.Add(sum(row) > supply).OnlyEnforceIf(discharging)
            model.Add(sum(row) <= supply).OnlyEnforceIf(discharging.Not())
            model.Add(states[t + 1] >= 0).OnlyEnforceIf(discharging)
    # The same limit per request. Redundant, but it lets the solver prove optimality quickly.
    model.Add(
        sum(
            w * n * modes[name][0]
            for variants_for_request, modes in zip(options(outage), choices)
            for name, (w, n) in variants_for_request.items()
            if name in modes
        )
        <= 4 * outage.budget
    )
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.max_time_in_seconds = 4
    if notes is not None:
        # Work-based limits stop at the same point on every run. Wall time is a backstop.
        solver.parameters.max_deterministic_time = 2
        solver.parameters.max_time_in_seconds = 15

    def maximize(expr, comfort=None):
        model.Maximize(expr)
        status = solver.Solve(model)
        if status != cp_model.OPTIMAL:
            if notes is None or not comfort or status != cp_model.FEASIBLE:
                raise ValueError(
                    "No proven optimum within time limit. Reduce scenario size."
                )
            notes.append(comfort)
        model.Add(expr == solver.Value(expr))
        if notes is not None:
            # Continue from the plan just found instead of searching from scratch.
            model.ClearHints()
            for modes in choices:
                for selected, flags in modes.values():
                    model.AddHint(selected, solver.Value(selected))
                    for x in flags.values():
                        model.AddHint(x, solver.Value(x))

    # Each optimization locks its best score before the next tie-break.
    if fixed:
        for i in sorted(
            range(len(active)), key=lambda i: (-outage.tasks[i].priority, i)
        ):
            maximize(active[i])
    else:
        for level in [3, 2, 1]:
            group = [
                i for i, request in enumerate(outage.tasks) if request.priority == level
            ]
            if not group:
                continue
            if level == 1:
                continue
            maximize(sum(active[i] for i in group))
            for due in sorted({outage.tasks[i].deadline for i in group})[:-1]:
                maximize(
                    sum(active[i] for i in group if outage.tasks[i].deadline == due)
                )
        if history:
            # Lexicographic max-min projected satisfaction, including neutral newcomers.
            people = sorted(
                {
                    request.resident
                    for request, variants_for_request in zip(
                        outage.tasks, options(outage)
                    )
                    if variants_for_request
                }
            )
            values = []
            for person in people:
                req, done, _ = history.get(person, [0, 0, 0])
                indices = [
                    i
                    for i, (request, variants_for_request) in enumerate(
                        zip(outage.tasks, options(outage))
                    )
                    if request.resident == person and variants_for_request
                ]
                value = model.NewIntVar(0, 1000000, "ratio")
                model.AddDivisionEquality(
                    value,
                    (done + sum(active[i] for i in indices)) * 1000000,
                    req + len(indices),
                )
                values.append(value)
            # Sort projected ratios inside the model so the worst score is fixed first.
            for j in range(len(values)):
                for k in range(len(values) - 1 - j):
                    lo = model.NewIntVar(0, 1000000, "low")
                    hi = model.NewIntVar(0, 1000000, "high")
                    model.AddMinEquality(lo, values[k : k + 2])
                    model.AddMaxEquality(hi, values[k : k + 2])
                    values[k : k + 2] = [lo, hi]
            for value in values:
                maximize(value)
            maximize(
                sum(
                    history.get(request.resident, [0, 0, 0])[2] * x
                    for request, x in zip(outage.tasks, active)
                )
            )
    maximize(sum(active))
    maximize(sum(originals), "full sessions")
    maximize(sum((len(active) - i) * x for i, x in enumerate(active)), "order")
    maximize(
        -sum(
            t * x
            for modes in choices
            for _, flags in modes.values()
            for t, x in flags.items()
        ),
        "early starts",
    )
    plan = [
        next(
            (
                dict(mode=name, slots=[t for t, x in flags.items() if solver.Value(x)])
                for name, (y, flags) in modes.items()
                if solver.Value(y)
            ),
            None,
        )
        for modes in choices
    ]
    validate(outage, plan)
    return plan
