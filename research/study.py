"""Research utility. Run from the project root with python -m research.study."""

import argparse, json, random, time, uuid, hashlib
from pathlib import Path
from powerwise.scheduler import schedule, options, validate, update
from powerwise.planner import plan, Session, Reply
from research.pilot import sequence


class BudgetReached(Exception):
    pass


class Metered(Session):
    def __init__(self, calls, log):
        super().__init__()
        self.remaining = calls
        self.log = log

    def ask(self, role, goal, context, schema=Reply):
        from openai import OpenAI

        message = (
            goal
            + " Respect authorized alternatives only. Use zero-based indices. "
            + json.dumps(context)
        )
        if self.remaining <= 0 or len(message.encode()) > 12000:
            raise BudgetReached()
        self.remaining -= 1
        entry = {"role": role, "status": "failed", "input_bytes": len(message.encode())}
        try:
            response = OpenAI(max_retries=0, timeout=25).chat.completions.create(
                model="gpt-4o-mini",
                max_completion_tokens=180,
                temperature=0,
                messages=[dict(role="user", content=message)],
                response_format=dict(
                    type="json_schema",
                    json_schema=dict(name="Reply", schema=schema.model_json_schema()),
                ),
            )
            self.tokens += response.usage.total_tokens
            entry.update(tokens=response.usage.total_tokens, model=response.model)
            reply = schema.model_validate_json(response.choices[0].message.content)
            self.logs.append([role, reply.model_dump()])
            entry["status"] = "ok"
            return reply
        finally:
            self.log.write(json.dumps(entry) + "\n")
            self.log.flush()


def evaluate(p, history, mode, consent, session=None, *, planner=plan):
    result = planner(p, history, mode, strict=True, session=session)
    offered = result["plan"]
    choices = options(p)
    available = {(i, m) for i, o in enumerate(choices) for m in o if m != "full"}
    approved = available & consent
    past = history if mode in ("M2", "M3", "M5") else {}
    rejected = {
        (i, a["mode"])
        for i, a in enumerate(offered)
        if a and a["mode"] != "full" and (i, a["mode"]) not in approved
    }
    delivered = offered
    if rejected:
        shortlist = (
            set(map(tuple, result["offers"]))
            if result["metrics"]["rounds"]
            else available
        )
        delivered = schedule(p, past, shortlist & approved, fixed=mode == "M1")
    load = validate(p, delivered)
    rows = []
    for i, (r, o, a, b) in enumerate(
        zip(p.tasks, choices, offered, delivered, strict=True)
    ):
        if b and b["mode"] != "full" and (i, b["mode"]) not in approved:
            raise ValueError("Unauthorized compromise")
        w, n = o[b["mode"]] if b else (0, 0)
        rows.append(
            dict(
                index=i,
                resident=r.resident,
                eligible=bool(o),
                original=result["initial"][i],
                proposed=a,
                accepted=bool(a and (i, a["mode"]) not in rejected),
                delivered=b,
                approved_modes=sorted(m for j, m in approved if j == i),
                wh=w * n / 4,
                minutes=n * 15,
            )
        )
    ledger = update(history, p, delivered)
    scores = [c / r for r, c, _ in ledger.values()]
    essential = [bool(b) for r, b in zip(p.tasks, delivered) if r.priority == 3]
    return dict(
        requests=rows,
        ledger=ledger,
        load=load,
        logs=result["logs"],
        offers=result["offers"],
        changed=delivered != result["initial"],
        rejections=len(rejected),
        minimum=min(scores, default=None),
        jain=sum(scores) ** 2 / (len(scores) * sum(x * x for x in scores))
        if any(scores)
        else None,
        completion=sum(map(bool, delivered)) / len(rows),
        full=sum(bool(b and b["mode"] == "full") for b in delivered) / len(rows),
        essential=sum(essential) / len(essential) if essential else None,
        tokens=result["metrics"]["tokens"],
        rounds=result["metrics"]["rounds"],
    )


def run(live=False):
    folder = Path("runs") / uuid.uuid4().hex
    folder.mkdir(parents=True)
    print(folder, flush=True)
    sources = {
        f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
        for f in [
            "powerwise/scheduler.py",
            "powerwise/planner.py",
            "research/pilot.py",
            "research/study.py",
        ]
    }
    (folder / "manifest.json").write_text(
        json.dumps(
            dict(
                hashes=sources,
                live=live,
                transport="OpenAI structured pilot" if live else "local",
            ),
            indent=2,
        )
    )
    with (folder / "events.jsonl").open("w") as out, (folder / "calls.jsonl").open(
        "w"
    ) as calls:
        session = Metered(1, calls) if live else None
        for seed in range(1 if live else 12):
            events = list(sequence(seed, "mixed"))
            rng = random.Random(1000 + seed)
            permissions = [
                {
                    (i, m)
                    for i, o in enumerate(options(p))
                    for m in o
                    if m != "full" and rng.random() < 0.75
                }
                for p in events
            ]
            for mode in ["M3"] if live else ["M1", "M2-blind", "M2"]:
                history = {}
                for step, (p, consent) in enumerate(zip(events, permissions)):
                    start = time.perf_counter()
                    record = dict(
                        seed=seed,
                        step=step,
                        mode=mode,
                        outage=p.model_dump(),
                        consent=sorted(consent),
                    )
                    try:
                        result = evaluate(p, history, mode, consent, session)
                        history = result["ledger"]
                        record.update(result, status="ok")
                    except Exception as exc:
                        record.update(status=type(exc).__name__)
                        if not live:
                            raise
                    finally:
                        record["seconds"] = time.perf_counter() - start
                        out.write(json.dumps(record) + "\n")
                        out.flush()
                    if live and not session.remaining:
                        print(record["status"], session.tokens)
                        return


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.live:
        from dotenv import load_dotenv

        load_dotenv(".env")
    run(args.live)
