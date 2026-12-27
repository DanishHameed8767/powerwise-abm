"""No inference. Run with Python 3.12 in the same directory as live.jsonl."""
from pathlib import Path
import csv,math,statistics as st,json,random
from collections import Counter
from importlib.metadata import version
root=Path(__file__).parent
trials=[json.loads(line) for line in (root/'live.jsonl').read_text().splitlines()]
assert [d['seed'] for d in trials]==list(range(2000,2024))
rows=[]
calls=[]
offers=[]
for d in trials:
    people=d['people']
    assert len(people)==4 and d['watts']==200
    rules,crew=[d['result'][key][0] for key in ('rules','crew')]
    assert rules['first']==crew['first']
    line=dict(seed=d['seed'],energy_Wh=d['wh'],opening_min=' '.join(str(15*t) for t in rules['first']))
    assert len(d['calls'])==crew['calls']==len(crew['decisions'])<=4
    calls.extend(d['calls'])
    for offer,call in zip(crew['decisions'],d['calls'],strict=True):
        i=offer['id']-1
        minutes=offer['authorized_minutes']
        assert int(json.loads(call['reply'])['code'])*15==minutes
        minimum=15*people[i]['minimum']
        assert minutes==0 or minimum<=minutes<=offer['ceiling']
        offers.append((minimum,minutes,offer['ceiling']))
    for label,evt in [('rules',rules),('crew',crew)]:
        load=[0]*8
        for i,(p,n,t) in enumerate(zip(people,evt['lengths'],evt['starts'],strict=True)):
            if not n:continue
            assert p['minimum']<=n<=4 and p['earliest']<=t<=p['deadline']-n
            if label=='crew' and crew['decisions']:
                offer=next(o for o in crew['decisions'] if o['id']==i+1)
                assert 0<offer['authorized_minutes']<=15*n<=offer['ceiling']
            for slot in range(t,t+n):load[slot]+=100
        assert load==evt['load'] and max(load)<=200 and sum(load)<=4*d['wh']
        line[label+'_served']=sum(map(bool,evt['lengths']))
        line[label+'_full']=evt['lengths'].count(4)
        line[label+'_minutes']=sum(evt['lengths'])*15
        line[label+'_allocation_min']=' '.join(str(15*t) for t in evt['lengths'])
    line['difference_pp']=25*(line['crew_served']-line['rules_served'])
    rows.append(line)
assert len(calls)==len(set(c['id'] for c in calls))<=96
with (root/'comparison.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def report(field):
 x=[r['crew_'+field]-r['rules_'+field] for r in rows]
 scale=25 if field!='minutes' else 1/4
 mu=st.mean(x)*scale
 width=2.068658*st.stdev(x)*scale/math.sqrt(24)
 print(field,[sum(r[key+'_'+field] for r in rows) for key in ['rules','crew']],mu,mu-width,mu+width,Counter(x))
for field in ['served','full','minutes']:report(field)
delta=[r['difference_pp'] for r in rows]
n=sum(bool(v) for v in delta)
wins=sum(v>0 for v in delta)
print('sign p',min(1,2*sum(math.comb(n,k) for k in range(min(n-wins,wins)+1))/2**n))
print('flexible, at ceiling, at floor, withdraw',sum(m<c for m,a,c in offers),sum(m<c and a==c for m,a,c in offers),sum(m<c and a==m for m,a,c in offers),sum(a==0 for m,a,c in offers))
print('tokens',len(calls),set(c['model'] for c in calls))
i,o=[sum(c['usage'][field+'_tokens'] for c in calls) for field in ['prompt','completion']]
print(i,o,i+o,(i*.15+o*.6)/1e6,max(c['usage']['prompt_tokens'] for c in calls),max(c['usage']['completion_tokens'] for c in calls))
print('CrewAI',version('crewai'))
