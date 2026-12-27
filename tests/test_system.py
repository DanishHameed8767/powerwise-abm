"""Test system checks."""

import unittest, tempfile
from pathlib import Path
from powerwise import storage
from powerwise.scheduler import Activity, Outage, validate
from powerwise.planner import plan, Reply, Proposal, Session


def scenario():
    return Outage(
        usable=200,
        reserve=100,
        inverter=100,
        hours=1,
        tasks=[
            Activity(
                resident=n,
                activity="Work",
                watts=100,
                minutes=60,
                earliest=0,
                deadline=60,
                priority=1,
                shorter=30,
            )
            for n in ["A", "B"]
        ],
    )


class Fake(Session):
    def ask(self, role, goal, context, schema=Reply):
        self.logs.append([role, {}])
        return Reply(
            proposals=[Proposal(index=i, mode="short") for i in range(2)]
            if context.get("dialogue") and role == "Negotiator"
            else [],
            explanation="offer",
        )


class Tests(unittest.TestCase):
    def test_limits(self):
        p = scenario()
        with self.assertRaises(ValueError):
            validate(p, [dict(mode="full", slots=list(range(4)))] * 2)
        p.reserve = 200
        self.assertEqual(plan(p, {})["ledger"], {})

    def test_rotation(self):
        p = scenario()
        for r in p.tasks:
            r.shorter = 0
        first = plan(p, {})
        self.assertNotEqual(first["plan"], plan(p, first["ledger"])["plan"])
        p.tasks[0].priority = 3
        self.assertTrue(plan(p, {"B": [10, 0, 10]})["plan"][0])

    def test_crew(self):
        p = scenario()
        result = plan(p, {}, "M5", True, Fake())
        self.assertEqual(result["metrics"]["completion"], 1)
        self.assertEqual(len(result["logs"]), 5)
        p.usable = 300
        p.inverter = 200
        self.assertFalse(plan(p, {}, "M5", True, Fake())["logs"])

    def test_database(self):
        old = storage.DB
        self.addCleanup(setattr, storage, "DB", old)
        with tempfile.TemporaryDirectory() as folder:
            storage.DB = Path(folder) / "test.db"
            p = scenario()
            result = plan(p, {})
            storage.commit("home", "one", 0, p, result)
            with self.assertRaises(ValueError):
                storage.commit("home", "one", 0, p, result)
            storage.experiment([p, p], ["M1", "M2"], 2)
            db = storage.connect()
            self.assertEqual(storage.state(db, "home"), (1, result["ledger"]))
            self.assertEqual(
                db.execute("SELECT count(*) FROM experiment_results").fetchone()[0], 8
            )
            db.close()
