"""Research utility. Run from the project root with python -m research.pilot."""

"""Offline paired pilot. Run from project root."""
import csv, random, statistics
from powerwise.scheduler import Activity, Outage
from powerwise.planner import plan


def sequence(seed, kind):
    rng = random.Random(seed)
    names = list("ABCD")
    rng.shuffle(names)
    for step in range(8):
        tasks = []
        for i, name in enumerate(names):
            mixed = kind == "mixed"
            tasks.append(
                Activity(
                    resident=name,
                    activity="Study",
                    watts=rng.choice([80, 120, 160]) if mixed else 100,
                    minutes=60,
                    earliest=0,
                    deadline=rng.choice([60, 120]) if mixed else 120,
                    priority=3 if mixed and i == step % 4 else 1,
                    shorter=30 if mixed and i % 2 else 0,
                )
            )
        yield Outage(
            usable=100 + rng.choice([160, 200, 240]) if mixed else 300,
            reserve=100,
            inverter=240,
            hours=2,
            tasks=tasks,
        )


def run():
    with open("pilot.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "scenario",
                "seed",
                "model",
                "outage",
                "jain",
                "minimum",
                "completion",
                "essential",
                "full",
                "violations",
            ]
        )
        for kind in ["equal", "mixed"]:
            for seed in range(12):
                events = list(sequence(seed, kind))
                for mode in ["M1", "M2"]:
                    history = {}
                    for step, p in enumerate(events, 1):
                        out = plan(p, history, mode, strict=True)
                        history = out["ledger"]
                        m = out["metrics"]
                        writer.writerow(
                            [
                                kind,
                                seed,
                                mode,
                                step,
                                m["jain"],
                                m["minimum"],
                                m["completion"],
                                m["essential"],
                                sum(
                                    bool(a and a["mode"] == "full") for a in out["plan"]
                                )
                                / 4,
                                m["violations"],
                            ]
                        )


if __name__ == "__main__":
    run()
