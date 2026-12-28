"""Offline bargaining over an hour of work. One slot is 15 minutes at 100 W."""
from dataclasses import dataclass
from itertools import product
from functools import lru_cache

POLICIES = {
    "direct": "Original requests only",
    "once": "One offer",
    "refill": "One offer + full-hour refill",
    "counter": "Counteroffers",
    "memory": "Counteroffers with memory",
    "informed": "Fully informed optimizer",
}


@dataclass(frozen=True)
class Resident:
    name: str
    minimum: int
    earliest: int = 0
    deadline: int = 4
    essential: bool = False

    def threshold(self, previous, remembers):
        # After two consecutive concessions, insist on the full session once.
        return 4 if remembers and previous.reductions >= 2 else self.minimum

    def respond(self, offered, previous, remembers):
        """Choose privately whether an uninterrupted offer is useful."""
        threshold = self.threshold(previous, remembers)
        return offered >= threshold

    def counteroffer(self, offered, previous, remembers):
        """An accepted duration is a ceiling. A rejected offer may be extended."""
        minimum = self.threshold(previous, remembers)
        ceiling = offered if offered >= minimum else 4
        return [0, *range(minimum, ceiling + 1)]


@dataclass(frozen=True)
class History:
    served: int = 0
    reductions: int = 0
    denials: int = 0
    longest: int = 0
    minutes: int = 0

    def record(self, slots):
        streak = 0 if slots else self.denials + 1
        return History(
            self.served + bool(slots),
            self.reductions + 1 if 0 < slots < 4 else 0,
            streak,
            max(streak, self.longest),
            self.minutes + 15 * slots,
        )


@lru_cache(maxsize=4096)
def place(windows, lengths, capacity, powers):
    """Earliest feasible contiguous placement, checked against simultaneous power."""
    loads = [0] * 8
    starts = []

    def search(i):
        if i == len(lengths):
            return True
        n = lengths[i]
        first, last = windows[i]
        for t in range(first, last - n + 1) if n else [0]:
            if any(loads[j] + powers[i] > capacity for j in range(t, t + n)):
                continue
            starts.append(t if n else None)
            for j in range(t, t + n):
                loads[j] += powers[i]
            if search(i + 1):
                return True
            starts.pop()
            for j in range(t, t + n):
                loads[j] -= powers[i]
        return False

    return tuple(starts) if search(0) else None


def allocate(people, choices, budget, capacity, equal=False):
    """Rank feasible duration vectors, breaking exact ties by submission order."""
    powers = tuple(getattr(p, "watts", 100) for p in people)
    windows = tuple((p.earliest, p.deadline) for p in people)
    best = None
    for lengths in product(*choices):
        if sum(n*w for n,w in zip(lengths, powers)) > budget:
            continue
        essential = sum(bool(n) for p, n in zip(people, lengths) if p.essential)
        score = (
            essential,
            sum(map(bool, lengths)),
            sum(lengths),
            -sum(n * n for n in lengths) if equal else lengths.count(4),
            lengths,
        )
        if best and score <= best[0]:
            continue
        starts = place(windows, lengths, capacity, powers)
        if starts is not None:
            best = score, lengths, starts
    return best[1:]


def negotiate(people, history, wh, watts, policy):
    if (
        policy not in POLICIES
        or not 1 <= len(people) <= 6
        or len(set(p.name for p in people)) != len(people)
    ):
        raise ValueError("Choose a policy and one unique name per resident.")
    if (
        wh < 0
        or watts < 0
        or any(
            not 1 <= p.minimum <= 4
            or not 0 <= p.earliest <= p.deadline - 4
            or p.deadline > 8
            for p in people
        )
    ):
        raise ValueError("Each time window must allow a full hour within two hours.")
    budget, capacity = wh * 4, watts
    thresholds = [
        p.threshold(h, policy == "memory") for p, h in zip(people, history, strict=True)
    ]
    messages = []

    def say(turn, person, line):
        messages.append((turn, person, line))

    def modes(low, high=4):
        return [0, *range(low, high + 1)]

    say(
        1,
        "Mediator",
        f"{wh} Wh available. We can run {watts // 100} devices together. Each 15 minutes costs 25 Wh."
        if all(getattr(p, "watts", 100) == 100 for p in people) else f"{wh} Wh available, {watts} W simultaneous limit.",
    )
    if policy in ("direct", "informed"):
        choices = [modes(t if policy == "informed" else 4) for t in thresholds]
        lengths, starts = allocate(people, choices, budget, capacity)
        first = lengths
        say(
            1,
            "Scheduler",
            "Using all declared minimums."
            if policy == "informed"
            else "Only full hours may be scheduled.",
        )
    else:
        first, starts = allocate(
            people, [modes(1)] * len(people), budget, capacity, True
        )
        lengths = list(first)
        choices = []
        for i, (p, n, t) in enumerate(zip(people, first, thresholds)):
            say(
                1,
                "Mediator",
                f"{p.name}, can you use {15*n} minutes?"
                if n
                else f"{p.name}, there is no slot for you in this offer.",
            )
            if p.respond(n, history[i], policy == "memory"):
                say(1, p.name, f"I accept {15*n} minutes.")
                choices.append([0, n])
            else:
                lengths[i] = 0
                reason = (
                    "I shortened my last two sessions. "
                    if policy == "memory" and history[i].reductions >= 2
                    else ""
                )
                say(
                    1,
                    p.name,
                    reason
                    + (
                        "I decline."
                        if policy in ("once", "refill")
                        else f"I need at least {15*t} minutes. I can accept up to 60."
                    ),
                )
                choices.append(
                    p.counteroffer(n, history[i], policy == "memory")
                    if policy in ("counter", "memory")
                    else [0]
                )
        if policy == "refill" and not all(lengths):
            # Reassign unused energy without eliciting counteroffers.
            lengths, starts = allocate(
                people, [[0, n] if n else [0, 4] for n in lengths], budget, capacity
            )
            say(
                1,
                "Mediator",
                "I can reassign released capacity only as a full session.",
            )
        if policy in ("counter", "memory") and not all(lengths):
            say(
                2,
                "Mediator",
                "I will check the counteroffers. Can anyone release time from an accepted slot?",
            )
            for i, (p, n, t) in enumerate(zip(people, first, thresholds)):
                if p.respond(n, history[i], policy == "memory"):
                    choices[i] = p.counteroffer(n, history[i], policy == "memory")
                    say(
                        2,
                        p.name,
                        f"I can reduce my offer to {15*t} minutes."
                        if t < n
                        else f"I need all {15*n} minutes.",
                    )
            lengths, starts = allocate(people, choices, budget, capacity)
            for p, n in zip(people, lengths):
                if n:
                    say(2, p.name, f"I accept the revised {15*n} minutes.")
        starts = [s if n else None for s, n in zip(starts, lengths)]
    if policy in ("counter", "memory", "refill"):
        for resident, opening, floor, delivered in zip(
            people, first, thresholds, lengths
        ):
            if opening >= floor and not delivered:
                say(
                    2 if policy != "refill" else 1,
                    "Mediator",
                    f"{resident.name}, your provisional offer was withdrawn. The winning allocation gave you no slot.",
                )
    # Check delivered service independently of proposal generation.
    load = [0] * 8
    for p, t, n, start in zip(people, thresholds, lengths, starts):
        if n:
            if not t <= n <= 4 or not p.earliest <= start <= p.deadline - n:
                raise ValueError("Unacceptable session")
            for slot in range(start, start + n):
                load[slot] += getattr(p, "watts", 100)
    if max(load) > watts or sum(load) > 4 * wh:
        raise ValueError("Power limit exceeded")
    say(
        2 if messages[-1][0] == 2 else 1,
        "Scheduler",
        f"{sum(map(bool,lengths))} of {len(people)} served. {sum(load)/4:g} Wh used.",
    )
    return dict(
        messages=messages,
        first=first,
        lengths=lengths,
        starts=starts,
        thresholds=thresholds,
        next_state=[h.record(n) for h, n in zip(history, lengths)],
        load=load,
    )
