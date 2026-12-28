"""Local PowerWise studio. Stored runs own snapshots independent of later edits."""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
import psycopg
from psycopg.types.json import Jsonb
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from fastapi.encoders import jsonable_encoder
from starlette.middleware.trustedhost import TrustedHostMiddleware
from powerwise.providers import live_allowed, live_provider, setting
from web.simulation import Household, Scenario, Request, simulate, archive


def db():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


@asynccontextmanager
async def lifespan(app):
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS pw_studio(
            id bigint generated always as identity primary key,
            kind text not null, data jsonb not null, created timestamptz default now())""")
        conn.execute("SELECT pg_advisory_xact_lock(425134)")
        if not conn.execute("SELECT 1 FROM pw_studio LIMIT 1").fetchone():
            people = [
                dict(name=n, minimum=m, watts=100, device=d, earliest=0, deadline=120)
                for n, m, d in [
                    ("Sara", 30, "Laptop"),
                    ("Ahmed", 60, "Exam PC"),
                    ("Zoya", 30, "Monitor"),
                    ("Ali", 45, "Workstation"),
                ]
            ]
            home = Household(name="Hameed household", people=people)
            scenario = Scenario(
                name="Evening outage",
                wh=300,
                reserve=0,
                watts=200,
                steps=3,
                policy="memory",
            )
            for kind, item in [("homes", home), ("cases", scenario)]:
                conn.execute(
                    "INSERT INTO pw_studio(kind,data) VALUES (%s,%s)",
                    (kind, Jsonb(item.model_dump())),
                )
    yield


app = FastAPI(title="PowerWise", lifespan=lifespan)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)


def fetch(conn, kind, key):
    row = conn.execute(
        "SELECT data FROM pw_studio WHERE kind=%s AND id=%s", (kind, key)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Record not found")
    return row["data"]


def save(kind, item, key=None):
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
         'models',(SELECT jsonb_agg(k) FROM jsonb_object_keys(data->'results') k),'source',data->'source','model',data->'model') ELSE data END AS data
         FROM pw_studio ORDER BY id DESC""").fetchall()
    return {
        k: [
            dict(id=r["id"], created=r["created"], **r["data"])
            for r in rows
            if r["kind"] == k
        ]
        for k in ("homes", "cases", "runs")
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


@app.delete("/api/{kind}/{key}", status_code=204)
def delete(kind: str, key: int):
    with db() as conn:
        if not conn.execute(
            "DELETE FROM pw_studio WHERE kind=%s AND id=%s", (kind, key)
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
