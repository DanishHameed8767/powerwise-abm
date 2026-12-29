"""Integration smoke test. All changes use an isolated, temporary PostgreSQL schema."""

import os
from uuid import uuid4
import psycopg
from psycopg import sql
from fastapi.testclient import TestClient
from web.api import app


def check(client):
    library = client.get("/api/library").json()
    ids = {}
    for kind in ("homes", "cases"):
        record = library[kind][0]
        data = {k: v for k, v in record.items() if k not in ("id", "created")}
        res = client.post("/api/" + kind, json=data)
        assert res.status_code == 201, res.text
        ids[kind] = res.json()["id"]
        data["name"] = "Edited " + kind
        if kind == "homes":
            data["appliances"][0]["watts"] = 145
        else:
            data["hours"] = 3
        assert client.put(f"/api/{kind}/{ids[kind]}", json=data).status_code == 200
    payload = dict(home=ids["homes"], scenario=ids["cases"], engine="rules")
    res = client.post("/api/runs", json=payload)
    assert res.status_code == 201, res.text
    key = res.json()["id"]
    before = len(client.get("/api/library").json()["runs"])
    preview = client.post("/api/preview", json=dict(home=ids["homes"], scenario=ids["cases"], extra_hours=1))
    assert preview.status_code == 200, preview.text
    assert preview.json()["longer"]["hours"] == 4
    assert len(client.get("/api/library").json()["runs"]) == before
    bill = dict(home=ids["homes"], month="2026-12", units=200.0, total_rs=9000.0, note="Test bill")
    res = client.post("/api/bills", json=bill)
    assert res.status_code == 201, res.text
    bill_id = res.json()["id"]
    assert client.post("/api/bills", json=bill).status_code == 409
    assert client.post("/api/bills", json=dict(bill, home=999999999)).status_code == 404
    assert client.put(f"/api/bills/{bill_id}", json=dict(bill, total_rs=9500.0)).status_code == 200
    assert client.get("/api/library").json()["bills"][0]["total_rs"] == 9500
    for kind, entry in ids.items():
        url = f"/api/{kind}/{entry}"
        assert client.delete(url).status_code == 204
        assert client.delete(url).status_code == 404
    assert client.post("/api/runs", json=payload).status_code == 404
    assert client.get("/api/library").json()["bills"] == []
    run = client.get(f"/api/runs/{key}").json()
    assert run["home"]["appliances"][0]["watts"] == 145
    assert run["scenario"]["name"] == "Edited cases"
    assert set(run["results"]) == {"rules"} and run["mode"] == "household"
    assert client.get("/api/library").json()["runs"][0]["mode"] == "household"
    assert client.post("/api/homes", json={"name": "x", "people": []}).status_code == 422
    assert client.delete(f"/api/runs/{key}").status_code == 204
    assert client.get(f"/api/runs/{key}").status_code == 404


if __name__ == "__main__":
    name = "check_" + uuid4().hex
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
        try:
            os.environ["DATABASE_URL"] = psycopg.conninfo.make_conninfo(
                os.environ["DATABASE_URL"], options="-csearch_path=" + name
            )
            with TestClient(app) as client:
                check(client)
            print("PostgreSQL CRUD and saved snapshot replay passed.")
        finally:
            admin.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name))
            )
