"""Reproduce both schedules offline. Never construct a provider client."""
from pathlib import Path
import json, math, statistics
from powerwise.residents import History, negotiate
from powerwise.crew_residents import crew_event
from research.negotiation import events

ROOT = Path(__file__).resolve().parents[1] / "runs" / "confirm24"

class ArchivedChoices:
    def __init__(self, row):
        self.calls = self.tokens = 0
        self.responses = iter(row["calls"])
        self.decisions = iter(row["result"]["crew"][0]["decisions"])

    def decide(self, index, info):
        saved = next(self.decisions)
        reply = json.loads(next(self.responses)["reply"])
        self.justification = reply["statement"][:240]
        assert saved["id"] == index + 1
        assert saved["round"] == info["round"]
        assert int(reply["code"])*15 == saved["authorized_minutes"]
        return reply["code"]

def read_study():
    rows = [json.loads(line) for line in (ROOT/"live.jsonl").read_text().splitlines()]
    if [r["seed"] for r in rows] != list(range(2000,2024)):
        raise ValueError("Study is incomplete")
    return rows

def replay(row):
    people,wh,watts = next(events(row["seed"],"base"))
    from dataclasses import asdict
    assert [asdict(p) for p in people]==row["people"] and (wh,watts)==(row["wh"],row["watts"])
    state=[History() for _ in people]
    rule=negotiate(people,state,wh,watts,"counter")
    archived=ArchivedChoices(row)
    crew=crew_event(people,state,wh,watts,False,archived)
    assert next(archived.responses,None) is None and next(archived.decisions,None) is None
    for arm,event in [('rules',rule),('crew',crew)]:
        saved=row['result'][arm][0]
        for field in ('first','lengths','starts','load','thresholds'):
            if list(event[field])!=saved[field]:
                raise ValueError(f"Replay mismatch: {arm} {field}")
    return rule,crew

def summarize(rows):
    def event(row,arm):
        return row['result'][arm][0]
    totals={}
    for arm in ('rules','crew'):
        slots=[n for r in rows for n in event(r,arm)['lengths']]
        totals[arm]=(sum(map(bool,slots)),slots.count(4),sum(slots)*15)
    diff=[25*(sum(map(bool,event(r,'crew')['lengths']))-sum(map(bool,event(r,'rules')['lengths']))) for r in rows]
    avg=statistics.mean(diff)
    half=2.068658*statistics.stdev(diff)/math.sqrt(len(rows))
    return totals,diff,avg,avg-half,avg+half


def replay_tasks(row):
    """Execute CrewAI roles and tasks with the saved completion as the ONLY backend."""
    from powerwise.crew_residents import ResidentCrew
    people,wh,watts=next(events(row["seed"],"base"))
    replies=iter(row['calls'])
    def from_disk(prompt):
        response=json.loads(next(replies)['reply'])
        crew.justification=response['statement'][:240]
        return response['code']
    crew=ResidentCrew(people,backend=from_disk)
    outcome=crew_event(people,[History() for _ in people],wh,watts,False,crew)
    if next(replies,None) is not None or crew.calls or crew.tokens:
        raise ValueError('Unexpected response count')
    original=row['result']['crew'][0]
    for field in ('lengths','starts','load','decisions'):
        if list(outcome[field])!=original[field]:
            raise ValueError('Mismatch during CrewAI task replay: '+field)
    return len(outcome['decisions'])
