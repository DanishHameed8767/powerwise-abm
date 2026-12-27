"""Offline checks of the observations used in the article and supervisor demo."""
from powerwise.evidence import read_study, summarize, replay
import json, csv
from powerwise.evidence import ROOT

def test_paper_table_and_configs():
    rows = read_study()
    totals,deltas,mu,lo,hi=summarize(rows)
    assert totals=={'rules':(82,22,3300),'crew':(65,31,3105)}
    assert (deltas.count(-25),deltas.count(0))==(17,7)
    assert [round(v,2) for v in [mu,lo,hi]]==[-17.71,-22.61,-12.81]
    with (ROOT/'comparison.csv').open() as f:
        for r,observation in zip(rows,csv.DictReader(f),strict=True):
            assert int(observation['seed'])==r['seed']
            for key,event in zip(('rules','crew'),replay(r),strict=True):
                assert [int(v) for v in observation[key+'_allocation_min'].split()]==[15*n for n in event['lengths']]
                assert sum(event['load'])<=4*r['wh']
                assert max(event['load'])<=r['watts']
            for decision,call in zip(r['result']['crew'][0]['decisions'],r['calls'],strict=True):
                assert json.loads(call['reply'])['statement'][:240] in str(r['result']['crew'][0]['messages']) or any(json.loads(call['reply'])['statement'][:240] in m[2] for m in r['result']['crew'][0]['messages'])
