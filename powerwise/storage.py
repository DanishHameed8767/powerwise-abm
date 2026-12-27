"""SQLite persistence for households, approvals and experiments."""

import sqlite3, json, uuid
from contextlib import closing
from pathlib import Path
from powerwise.planner import plan
from powerwise.scheduler import update, validate, options

DB = Path(__file__).resolve().parents[1] / "powerwise.db"


def connect():
    db = sqlite3.connect(DB, timeout=15)
    db.executescript(
        """
    CREATE TABLE IF NOT EXISTS households(id TEXT PRIMARY KEY,profile TEXT);
    CREATE TABLE IF NOT EXISTS residents(home TEXT,name TEXT,preferences TEXT,PRIMARY KEY(home,name));
    CREATE TABLE IF NOT EXISTS appliances(home TEXT,name TEXT,watts INTEGER,compatibility TEXT,PRIMARY KEY(home,name));
    CREATE TABLE IF NOT EXISTS outage_events(id TEXT PRIMARY KEY,home TEXT,start DEFAULT CURRENT_TIMESTAMP,version INTEGER,scenario TEXT,result TEXT,UNIQUE(home,version));
    CREATE TABLE IF NOT EXISTS activity_requests(id TEXT PRIMARY KEY,event TEXT,details TEXT);
    CREATE TABLE IF NOT EXISTS allocations(request TEXT PRIMARY KEY,event TEXT,schedule TEXT,wh REAL,status TEXT);
    CREATE TABLE IF NOT EXISTS fairness_ledger(home TEXT,name TEXT,requested INTEGER,completed INTEGER,unmet INTEGER,streak INTEGER,PRIMARY KEY(home,name));
    CREATE TABLE IF NOT EXISTS negotiation_logs(event TEXT,role TEXT,proposal TEXT);
    CREATE TABLE IF NOT EXISTS experiment_results(run TEXT,trial INTEGER,step INTEGER,model TEXT,scenario TEXT,result TEXT,PRIMARY KEY(run,trial,step,model));
    """
    )
    return db


def state(db, home):
    version = db.execute(
        "SELECT count(*) FROM outage_events WHERE home=?", (home,)
    ).fetchone()[0]
    return version, {
        n: [r, c, s]
        for n, r, c, s in db.execute(
            "SELECT name,requested,completed,streak FROM fairness_ledger WHERE home=?",
            (home,),
        )
    }


def commit(home, event, version, p, result):
    validate(p, result["plan"])
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        current, h = state(db, home)
        if current != version:
            raise ValueError("History changed. Replan.")
        db.execute(
            "INSERT INTO outage_events(id,home,version,scenario,result) VALUES(?,?,?,?,?)",
            (event, home, version + 1, p.model_dump_json(), json.dumps(result)),
        )
        db.execute(
            "INSERT OR REPLACE INTO households VALUES(?,?)", (home, p.model_dump_json())
        )
        for i, (r, o, a) in enumerate(zip(p.tasks, options(p), result["plan"])):
            key = f"{event}:{i}"
            db.execute(
                "INSERT OR REPLACE INTO residents VALUES(?,?,?)",
                (home, r.resident, r.model_dump_json()),
            )
            db.execute(
                "INSERT OR REPLACE INTO appliances VALUES(?,?,?,?)",
                (home, r.activity, r.watts, str(r.eco_watts)),
            )
            db.execute(
                "INSERT INTO activity_requests VALUES(?,?,?)",
                (key, event, r.model_dump_json()),
            )
            db.execute(
                "INSERT INTO allocations VALUES(?,?,?,?,?)",
                (
                    key,
                    event,
                    json.dumps(a),
                    o[a["mode"]][0] * len(a["slots"]) / 4 if a else 0,
                    a["mode"] if a else "deferred" if o else "ineligible",
                ),
            )
        for name, (r, c, s) in update(h, p, result["plan"]).items():
            db.execute(
                "INSERT OR REPLACE INTO fairness_ledger VALUES(?,?,?,?,?,?)",
                (home, name, r, c, r - c, s),
            )
        db.executemany(
            "INSERT INTO negotiation_logs VALUES(?,?,?)",
            [(event, role, json.dumps(msg)) for role, msg in result["logs"]],
        )


def experiment(sequence, modes, repeats):
    run = uuid.uuid4().hex
    with closing(connect()) as db:
        for trial in range(repeats):
            for mode in modes:
                history = {}
                for step, p in enumerate(sequence):
                    result = plan(p, history, mode, strict=True)
                    history = result["ledger"]
                    with db:
                        db.execute(
                            "INSERT INTO experiment_results VALUES(?,?,?,?,?,?)",
                            (
                                run,
                                trial,
                                step,
                                mode,
                                p.model_dump_json(),
                                json.dumps(result),
                            ),
                        )
    return run
