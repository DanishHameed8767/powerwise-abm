"""Matched simulation. Run python -m research.negotiation. No model or network access."""
import csv, random
from pathlib import Path
import numpy as np
import pandas as pd
from powerwise.residents import Resident, History, POLICIES, negotiate


def events(seed, case):
    rng = random.Random(seed)
    n = 3 if case == "three" else 4
    minima = [rng.choice([1, 2, 3, 4]) for _ in range(n)]
    for step in range(8):
        energy = rng.choice([150, 200, 250, 300])
        people = []
        for i in range(n):
            start = rng.choice([0, 2, 4]) if case == "windows" else 0
            minimum = (
                4
                if case == "rigid"
                else rng.choice([1, 2, 3, 4])
                if case == "changing"
                else minima[i]
            )
            people.append(
                Resident(
                    str(i),
                    minimum,
                    start,
                    start + 4 if case == "windows" else 8,
                    case == "essential" and i == step % n,
                )
            )
        rng.shuffle(people)
        yield people, dict(abundant=400, scarce=100).get(
            case, energy
        ), 100 if case == "peak" else 200


def run(root):
    root.mkdir(parents=True, exist_ok=True)
    with (root / "events.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            "case seed policy step resident wh inverter earliest deadline essential base_min effective_min first delivered start streak".split()
        )
        for case in [
            "base",
            "three",
            "scarce",
            "windows",
            "peak",
            "essential",
            "changing",
            "rigid",
            "abundant",
        ]:
            for seed in range(500, 560):
                seq = list(events(seed, case))
                for policy in POLICIES:
                    state = {}
                    for step, (people, wh, watts) in enumerate(seq):
                        result = negotiate(
                            people,
                            [state.get(p.name, History()) for p in people],
                            wh,
                            watts,
                            policy,
                        )
                        for i, p in enumerate(people):
                            state[p.name] = result["next_state"][i]
                            writer.writerow(
                                [
                                    case,
                                    seed,
                                    policy,
                                    step,
                                    p.name,
                                    wh,
                                    watts,
                                    p.earliest,
                                    p.deadline,
                                    int(p.essential),
                                    p.minimum,
                                    result["thresholds"][i],
                                    result["first"][i],
                                    result["lengths"][i],
                                    result["starts"][i],
                                    state[p.name].denials,
                                ]
                            )
    d = pd.read_csv(root / "events.csv")
    d["served"] = d.delivered.gt(0)
    d["full"] = d.delivered.eq(4)
    d["minutes"] = 15 * d.delivered
    d["reduction"] = d.served & ~d.full
    d["critical"] = d.served.where(d.essential == 1)
    keys = ["case", "seed", "policy"]
    d["repeat"] = d.reduction & d.groupby(keys + ["resident"]).reduction.shift(
        fill_value=False
    )
    x = d.groupby(keys).agg(
        service=("served", "mean"),
        minutes=("minutes", "mean"),
        full=("full", "mean"),
        streak=("streak", "max"),
        repeat=("repeat", "sum"),
        critical=("critical", "mean"),
    )
    x["minimum"] = (
        d.groupby(keys + ["resident"]).served.mean().groupby(level=[0, 1, 2]).min()
    )
    x.to_csv(root / "paired.csv")
    x.groupby(level=[0, 2]).mean().to_csv(root / "means.csv")
    rng = np.random.default_rng(42)
    with (root / "contrasts.csv").open("w") as file:
        w = csv.writer(file)
        w.writerow(
            [
                "case",
                "policy",
                "baseline",
                "metric",
                "delta",
                "low",
                "high",
                "wins",
                "ties",
                "losses",
            ]
        )
        for case, g in x.groupby(level=0):
            draws = rng.integers(0, 60, (10000, 60))
            for a, b in [
                ("once", "direct"),
                ("counter", "once"),
                ("counter", "refill"),
                ("memory", "counter"),
                ("informed", "counter"),
                ("counter", "direct"),
            ]:
                for metric in x.columns:
                    v = (
                        (g.xs(a, level=2)[metric] - g.xs(b, level=2)[metric])
                        .dropna()
                        .to_numpy()
                    )
                    if len(v):
                        w.writerow(
                            [
                                case,
                                a,
                                b,
                                metric,
                                v.mean(),
                                *np.quantile(v[draws].mean(1), [0.025, 0.975]),
                                sum(v > 0),
                                sum(v == 0),
                                sum(v < 0),
                            ]
                        )


if __name__ == "__main__":
    run(Path("runs/negotiation"))
