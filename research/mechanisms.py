"""Compute event-level counterfactuals from the paired records, with no model calls."""
from pathlib import Path
import pandas as pd

root = Path("runs/negotiation")
events = pd.read_csv(root / "events.csv")
events["useful"] = events.delivered > 0
events["initially_useful"] = events["first"] >= events["effective_min"]
events["lost_offer"] = events.initially_useful & ~events.useful
events["rescued"] = ~events.initially_useful & events.useful
events["required_hour"] = events.effective_min > events.base_min
keys = ["case", "seed", "step"]
counts = events.groupby(keys + ["policy"]).useful.sum().unstack()
assert counts["counter"].equals(counts["informed"])
counts.to_csv(root / "coverage_by_outage.csv")
base = events[(events["case"] == "base") & (events.policy == "counter")]
print("Base: accepted initially, displaced, rescued, served")
print(base[["initially_useful", "lost_offer", "rescued", "useful"]].sum())
print(
    "Household events with a displacement:", base.groupby(keys).lost_offer.any().sum()
)
print("Base: decisions with a raised threshold and denials among them")
affected = events.query('policy=="memory" and required_hour and case=="base"')
print(len(affected), sum(~affected.useful))
print("Outages matching the informed count:", len(counts))
