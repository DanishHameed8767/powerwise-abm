"""Archived paid provider comparison. Running this file spends API credits."""

from dotenv import load_dotenv
import json, uuid
from pathlib import Path
from research.study import Metered, evaluate
from powerwise.planner import Reply
from powerwise.scheduler import Activity, Outage


class Compact(Metered):
    def ask(self, role, goal, context, schema=Reply):
        records = dict(context)
        if "dialogue" in records:
            records["dialogue"] = [[r, v["proposals"]] for r, v in records["dialogue"]]
        return super().ask(
            role,
            role
            + ". "
            + goal
            + " Explain in at most 10 words. Only propose short modes for eligible tasks. Representatives only propose their own changes.",
            records,
            schema,
        )


import sys

if __name__ == "__main__" and sys.argv[1:] != ["--live"]:
    raise SystemExit("Paid study disabled. See README.md for local experiments.")

if __name__ == "__main__":
    load_dotenv(".env")
    p = Outage(
        hours=1,
        usable=250,
        reserve=100,
        inverter=200,
        tasks=[
            Activity(
                resident=n,
                activity="Study",
                watts=100,
                minutes=60,
                earliest=0,
                deadline=60,
                priority=1,
                shorter=30 if n != "C" else 0,
            )
            for n in "ABC"
        ],
    )
    history = {"A": [3, 3, 0], "B": [3, 2, 1], "C": [3, 1, 2]}
    folder = Path("runs") / uuid.uuid4().hex
    folder.mkdir(parents=True)
    print(folder, flush=True)
    with (folder / "calls.jsonl").open("w") as log:
        for mode in ["M2", "M3", "M5-blind", "M5"]:
            session = Compact(1 if mode == "M3" else 11, log)
            try:
                r = evaluate(p, history, mode, {(0, "short"), (1, "short")}, session)
                (folder / (mode + ".json")).write_text(
                    json.dumps(
                        dict(outage=p.model_dump(), history=history, result=r), indent=2
                    )
                )
                print(
                    mode,
                    r["ledger"],
                    r["tokens"],
                    r["rounds"],
                    r["offers"],
                    r["load"],
                    flush=True,
                )
            except Exception as e:
                print(mode, type(e).__name__, session.tokens, flush=True)
                break
