"""Rebuild loads and check permissions directly from the CSV, without importing the scheduler."""
import pandas as pd
from pathlib import Path


def audit(root):
    data = pd.read_csv(root / "events.csv")
    assert not data.duplicated(["case", "seed", "step", "policy", "resident"]).any()
    matches = data.groupby(["case", "seed", "step", "resident"])
    assert matches.size().eq(6).all()
    for col in ["wh", "inverter", "earliest", "deadline", "essential", "base_min"]:
        assert matches[col].nunique().eq(1).all()
    state = {}
    count = 0
    for key, rows in data.groupby(["case", "seed", "policy", "step"], sort=False):
        watts = [0] * 8
        for r in rows.itertuples():
            who = (*key[:3], r.resident)
            short, denied = state.get(who, (0, 0))
            minimum = 4 if r.policy == "memory" and short >= 2 else r.base_min
            assert minimum == r.effective_min
            n = r.delivered
            if n:
                assert minimum <= n <= 4 and r.earliest <= r.start <= r.deadline - n
                assert int(r.start) == r.start
                for t in range(int(r.start), int(r.start) + n):
                    watts[t] += 100
            else:
                assert pd.isna(r.start)
            if r.policy == "direct":
                assert n in (0, 4)
            if r.policy == "once":
                assert n == (r.first if r.first >= minimum else 0)
            if r.policy == "refill":
                assert n in ([0, r.first] if r.first >= minimum else [0, 4])
            if r.policy in ("memory", "counter") and r.first >= minimum:
                assert n <= r.first
            denied = 0 if n else denied + 1
            assert r.streak == denied
            state[who] = (short + 1 if 0 < n < 4 else 0, denied)
        assert sum(watts) <= 4 * r.wh and max(watts) <= r.inverter
        count += 1
    assert count == 25920
    print(len(data), "request records;", count, "schedules checked")


if __name__ == "__main__":
    audit(Path("runs/negotiation"))
