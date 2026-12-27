"""Test study checks."""

from tests.test_system import scenario
from powerwise.planner import plan, Reply, Proposal, Session
from research.study import evaluate


class Mock(Session):
    def ask(self, role, goal, context):
        assert not context["history"]
        self.logs.append([role, {}])
        return Reply(
            proposals=[Proposal(index=i, mode="short") for i in range(2)],
            explanation="reduce",
        )


def test_blind():
    p = scenario()
    for r in p.tasks:
        r.shorter = 0
    past = {"A": [10, 10, 0], "B": [10, 0, 10]}
    assert plan(p, past, "M2-blind")["plan"] == plan(p, {}, "M2")["plan"]


def test_rejection():
    result = evaluate(scenario(), {"A": [1, 1, 0]}, "M5-blind", set(), Mock())
    assert result["logs"][-1][0] == "Fairness auditor"
    assert result["rejections"] == 2
    assert result["full"] == result["completion"] == 0.5
    assert sum(x[0] for x in result["ledger"].values()) == 3
