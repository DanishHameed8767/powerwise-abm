"""Read-only cross-check of the values used in Tables II and III. No inference."""
from powerwise.evidence import read_study,replay,summarize,ROOT
import csv,json,statistics
from collections import Counter

def audit():
    rows=read_study()
    totals,deltas,avg,lo,hi=summarize(rows)
    assert totals=={"rules":(82,22,3300),"crew":(65,31,3105)}
    assert [round(x,2) for x in [avg,lo,hi]]==[-17.71,-22.61,-12.81]
    assert Counter(deltas)=={-25:17,0:7}
    calls=[]
    offers=[]
    with (ROOT/'comparison.csv').open() as file:
        for r,record in zip(rows,csv.DictReader(file),strict=True):
            assert r['seed']==int(record['seed']) and r['wh']==int(record['energy_Wh'])
            policies=replay(r)
            assert len(r['calls'])<=4
            for arm,e in zip(['rules','crew'],policies):
                mins=[15*n for n in e['lengths']]
                assert mins==[int(v) for v in record[arm+'_allocation_min'].split()]
                assert int(record[arm+'_minutes'])==sum(mins)
                assert int(record[arm+'_full'])==mins.count(60)
                assert int(record[arm+'_served'])==sum(map(bool,mins))
                assert sum(e['load'])<=4*r['wh'] and max(e['load'])<=r['watts']
            calls.extend(r['calls'])
            for i,offer in enumerate(policies[1]['decisions']):
                floor=r['people'][offer['id']-1]['minimum']*15
                if floor<offer['ceiling']:
                    offers.append(offer['authorized_minutes']==offer['ceiling'])
    assert len(calls)==len(set(c['id'] for c in calls))==88
    assert sum(c['usage']['total_tokens'] for c in calls)==34623
    assert len(offers)==45 and sum(offers)==39
    with (ROOT.parent/'negotiation'/'means.csv').open() as f:
        base={x['policy']:round(100*float(x['service']),2) for x in csv.DictReader(f) if x['case']=='base'}
    assert base['counter']==79.95 and base['refill']==68.59 and base['memory']==73.70
    print('PASS: 24 matched pairs, 48 schedules, 88 archived responses, Table II totals, intervals and Table III service rates.')
if __name__=='__main__':
    audit()
