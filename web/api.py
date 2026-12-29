"""Local PowerWise studio. Stored runs own snapshots independent of later edits."""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Literal
import psycopg
from psycopg.types.json import Jsonb
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from fastapi.encoders import jsonable_encoder
from starlette.middleware.trustedhost import TrustedHostMiddleware
from powerwise.providers import live_allowed, live_provider, setting
from powerwise.household import run_outages
from web.simulation import Bill, Household, Preview, Scenario, Request, Words, Play, simulate, archive, example, understand, play


def db():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


@asynccontextmanager
async def lifespan(app):
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS pw_studio(
            id bigint generated always as identity primary key,
            kind text not null, data jsonb not null, created timestamptz default now())""")
        conn.execute("SELECT pg_advisory_xact_lock(425134)")
        if not conn.execute(
            "SELECT 1 FROM pw_studio WHERE kind IN ('households','outages') LIMIT 1"
        ).fetchone():
            home, scenario = example()
            for kind, item in [("households", home), ("outages", scenario)]:
                conn.execute(
                    "INSERT INTO pw_studio(kind,data) VALUES (%s,%s)",
                    (kind, Jsonb(item.model_dump())),
                )
    yield


# Households saved by the earlier one-hour model stay in the table as "homes" and "cases".
KINDS = dict(homes="households", cases="outages", runs="runs", bills="bills")

app = FastAPI(title="PowerWise", lifespan=lifespan)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)


def fetch(conn, kind, key):
    kind = KINDS[kind]
    row = conn.execute(
        "SELECT data FROM pw_studio WHERE kind=%s AND id=%s", (kind, key)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Record not found")
    return row["data"]


def save(kind, item, key=None):
    kind = KINDS[kind]
    data = Jsonb(jsonable_encoder(item))
    with db() as conn:
        if key is None:
            row = conn.execute(
                "INSERT INTO pw_studio(kind,data) VALUES (%s,%s) RETURNING id",
                (kind, data),
            )
        else:
            row = conn.execute(
                "UPDATE pw_studio SET data=%s WHERE kind=%s AND id=%s RETURNING id",
                (data, kind, key),
            )
        result = row.fetchone()
        if not result:
            raise HTTPException(404, "Record not found")
        return result


@app.get("/api/mode")
def mode():
    try:
        provider = live_provider()
    except ValueError:
        return {"live": False}
    return {
        "live": live_allowed() and bool(setting(provider.key_name)),
        "model": provider.label,
        "service": provider.title,
    }


@app.get("/api/library")
def library():
    with db() as conn:
        rows = conn.execute("""SELECT id,kind,created,CASE WHEN kind='runs' THEN
         jsonb_build_object('family',data->'home'->'name','name',data->'scenario'->'name',
         'models',(SELECT jsonb_agg(k) FROM jsonb_object_keys(data->'results') k),'source',data->'source','model',data->'model','mode',data->'mode') ELSE data END AS data
         FROM pw_studio ORDER BY id DESC""").fetchall()
    return {
        k: [
            dict(id=r["id"], created=r["created"], **r["data"])
            for r in rows
            if r["kind"] == KINDS[k]
        ]
        for k in KINDS
    }


@app.post("/api/homes", status_code=201)
def create_home(home: Household):
    return save("homes", home)


@app.put("/api/homes/{key}")
def edit_home(key: int, home: Household):
    return save("homes", home, key)


@app.post("/api/cases", status_code=201)
def create_case(case: Scenario):
    return save("cases", case)


@app.put("/api/cases/{key}")
def edit_case(key: int, case: Scenario):
    return save("cases", case, key)


@app.post("/api/bills", status_code=201)
def create_bill(bill: Bill):
    return save_bill(bill)


@app.put("/api/bills/{key}")
def edit_bill(key: int, bill: Bill):
    return save_bill(bill, key)


def save_bill(bill, key=None):
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(425135)")
        fetch(conn, "homes", bill.home)
        if key is not None:
            fetch(conn, "bills", key)
        duplicate = conn.execute(
            "SELECT id FROM pw_studio WHERE kind='bills' AND data->>'home'=%s AND data->>'month'=%s AND (%s::bigint IS NULL OR id<>%s)",
            (str(bill.home), bill.month, key, key),
        ).fetchone()
        if duplicate:
            raise HTTPException(409, "This month already has a bill. Edit that bill instead.")
        if key is None:
            row = conn.execute("INSERT INTO pw_studio(kind,data) VALUES ('bills',%s) RETURNING id", (Jsonb(bill.model_dump()),))
        else:
            row = conn.execute("UPDATE pw_studio SET data=%s WHERE kind='bills' AND id=%s RETURNING id", (Jsonb(bill.model_dump()), key))
        return row.fetchone()


@app.post("/api/preview")
def preview(request: Preview):
    """Compare one longer first outage locally without saving or calling AI."""
    with db() as conn:
        home = Household.model_validate(fetch(conn, "homes", request.home))
        original = Scenario.model_validate(fetch(conn, "cases", request.scenario))
    if original.hours + request.extra_hours > 12:
        raise HTTPException(422, "The longer outage must fit within 12 hours.")
    base = original.model_copy(update={"steps": 1, "outages": []})
    longer = base.model_copy(update={"hours": base.hours + request.extra_hours})
    try:
        return dict(baseline=run_outages(home, base)[0], longer=run_outages(home, longer)[0])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.delete("/api/{kind}/{key}", status_code=204)
def delete(kind: Literal["homes", "cases", "runs", "bills"], key: int):
    with db() as conn:
        if kind == "homes":
            conn.execute("SELECT pg_advisory_xact_lock(425135)")
            conn.execute("DELETE FROM pw_studio WHERE kind='bills' AND data->>'home'=%s", (str(key),))
        if not conn.execute(
            "DELETE FROM pw_studio WHERE kind=%s AND id=%s", (KINDS[kind], key)
        ).rowcount:
            raise HTTPException(404, "Record not found")
    return Response(status_code=204)


@app.get("/api/runs/{key}")
def read_run(key: int):
    with db() as conn:
        return fetch(conn, "runs", key)


crew_lock = Lock()


@app.post("/api/runs", status_code=201)
def run(request: Request):
    with db() as conn:
        home = fetch(conn, "homes", request.home)
        scenario = fetch(conn, "cases", request.scenario)
    try:
        if request.engine == "rules":
            result = simulate(home, scenario, "rules")
        else:
            with crew_lock:
                result = simulate(home, scenario, request.engine)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return save("runs", result)


@app.post("/api/understand")
def read_words(words: Words):
    """Draft appliance changes from plain language. Nothing is saved here."""
    with db() as conn:
        home = fetch(conn, "homes", words.home)
        scenario = fetch(conn, "cases", words.scenario)
    try:
        with crew_lock:
            return understand(home, scenario, words.person, words.text)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/play")
def play_resident(request: Play):
    """Return the next question for the person, or save the finished run."""
    with db() as conn:
        home = fetch(conn, "homes", request.home)
        scenario = fetch(conn, "cases", request.scenario)
    try:
        if request.others == "live":
            with crew_lock:
                result = play(home, scenario, request)
        else:
            result = play(home, scenario, request)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if result.get("waiting"):
        return result
    return dict(waiting=False, asked=result["asked"], **save("runs", result))


@app.get("/api/cohort")
def cohort():
    """Recompute descriptive metrics from each recorded matched pair."""
    from powerwise.evidence import read_study, summarize

    rows = read_study()
    totals, deltas, avg, lo, hi = summarize(rows)
    return dict(
        totals=totals,
        mean=avg,
        lower=lo,
        upper=hi,
        pairs=[
            dict(seed=row["seed"], difference=d)
            for row, d in zip(rows, deltas, strict=True)
        ],
    )


@app.get("/api/study/{seed}")
def recorded(seed: int, verify: bool = False):
    if not 2000 <= seed < 2024:
        raise HTTPException(404, "Unknown study seed")
    if verify:
        with crew_lock:
            return archive(seed, True)
    return archive(seed)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
