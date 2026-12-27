"""Research utility. Run from the project root with python -m research.offline_cases."""

from research.pilot import sequence
from research.study import evaluate
from powerwise.scheduler import options
import random, csv


def main():
    from pathlib import Path

    output = Path("runs/offline")
    output.mkdir(exist_ok=True, parents=True)
    with (output / "offline.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "seed",
                "step",
                "mode",
                "minimum",
                "completion",
                "full",
                "essential",
                "rejections",
            ]
        )
        for seed in range(100, 160):
            rng = random.Random(seed + 9000)
            histories = {m: {} for m in ["M2", "M2-blind", "M1"]}
            for step, p in enumerate(sequence(seed, "mixed")):
                consent = {
                    (i, m)
                    for i, o in enumerate(options(p))
                    for m in o
                    if m != "full" and rng.random() < 0.75
                }
                for mode, h in histories.items():
                    result = evaluate(p, h, mode, consent)
                    histories[mode] = result["ledger"]
                    writer.writerow(
                        [
                            seed,
                            step,
                            mode,
                            *[
                                result[k]
                                for k in [
                                    "minimum",
                                    "completion",
                                    "full",
                                    "essential",
                                    "rejections",
                                ]
                            ],
                        ]
                    )


if __name__ == "__main__":
    main()
