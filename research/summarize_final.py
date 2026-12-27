"""Research utility. Run from the project root with python -m research.summarize_final."""

import pandas as pd, numpy as np, json
from pathlib import Path


def main():
    root = Path("final_study")
    d = pd.read_csv(root / "offline.csv")
    assert len(d) == 1440
    x = d.groupby(["seed", "mode"]).agg(
        minimum=("minimum", "last"),
        completion=("completion", "mean"),
        full=("full", "mean"),
        essential=("essential", "mean"),
    )
    print(x.groupby("mode").mean())
    delta = x.xs("M2", level=1) - x.xs("M2-blind", level=1)
    print(delta.mean())
    print(
        np.quantile(
            delta.to_numpy()[
                np.random.default_rng(42).integers(0, 60, (10000, 60))
            ].mean(axis=1),
            [0.025, 0.975],
            axis=0,
        )
    )
    calls = json.loads((root / "calls.json").read_text())
    print(len(calls), sum(c["usage"]["total_tokens"] for c in calls))
    for f in root.glob("M*.json"):
        r = json.loads(f.read_text())["result"]
        print(
            f.stem,
            r.get("ledger"),
            r.get("offers"),
            sum(c["usage"]["total_tokens"] for c in calls if c["mode"] == f.stem),
        )


if __name__ == "__main__":
    main()
