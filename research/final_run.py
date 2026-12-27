"""Archived paid CrewAI experiment. Running this file spends API credits."""

import os, json, httpx, time
from pathlib import Path
from dotenv import load_dotenv

import sys

if __name__ == "__main__" and sys.argv[1:] != ["--live"]:
    raise SystemExit("Paid study disabled. See README.md for local experiments.")

if __name__ == "__main__":
    load_dotenv(".env")
    os.environ.update(
        CREWAI_DISABLE_TELEMETRY="true",
        OTEL_SDK_DISABLED="true",
        MODEL="gpt-4o-mini",
        OPENAI_MAX_RETRIES="0",
    )
    from research.study import evaluate
    from powerwise.scheduler import Activity, Outage
    from research.bounded_flow import Session
    import crewai
    from research import bounded_flow as flow

    folder = Path("runs") / ("crew-" + str(time.time_ns()))
    folder.mkdir(parents=True)
    calls = []
    original = httpx.Client.send

    def capped(self, request, **kwargs):
        if (
            request.url.host != "api.openai.com"
            or len(calls) >= 21
            or len(request.content) > 14000
        ):
            raise RuntimeError("cap")
        calls.append(dict(mode=mode, bytes=len(request.content)))
        response = original(self, request, **kwargs)
        response.read()
        body = response.json()
        calls[-1].update(
            status=response.status_code,
            usage=body.get("usage"),
            model=body.get("model"),
        )
        (folder / "calls.json").write_text(json.dumps(calls, indent=2))
        return response

    httpx.Client.send = capped

    class Brief(Session):
        def ask(self, role, goal, context, schema=flow.Reply):
            data = context.copy()
            if "dialogue" in data:
                data["dialogue"] = [[r, v["proposals"]] for r, v in data["dialogue"]]
            return super().ask(
                role,
                goal
                + " Use at most 10 words for explanation. Only A can offer short. Return JSON only.",
                data,
                schema,
            )

    p = Outage(
        hours=1,
        usable=200,
        reserve=100,
        inverter=150,
        tasks=[
            Activity(
                resident=n,
                activity="Work",
                watts=100,
                minutes=60,
                earliest=0,
                deadline=60,
                priority=1,
                shorter=30 if n == "A" else 0,
            )
            for n in "AB"
        ],
    )
    h = {"A": [3, 3, 0], "B": [3, 1, 2]}
    for mode in ["M2", "M2-blind", "M3", "M5-blind", "M5"]:
        session = Brief()
        start = time.monotonic()
        try:
            result = evaluate(p, h, mode, {(0, "short")}, session, planner=flow.plan)
            print(mode, result["ledger"], len(calls), flush=True)
        except Exception as e:
            result = dict(error=type(e).__name__, logs=session.logs)
            print(mode, type(e).__name__, len(calls), flush=True)
        (folder / (mode + ".json")).write_text(
            json.dumps(
                dict(
                    version=crewai.__version__,
                    scenario=p.model_dump(),
                    history=h,
                    result=result,
                    seconds=time.monotonic() - start,
                ),
                indent=2,
            )
        )
        if "error" in result:
            break
