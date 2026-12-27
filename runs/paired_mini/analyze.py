"""Offline analysis of the completed one-outage matched CrewAI pilot."""
import json,csv,math
from pathlib import Path
import numpy as np
root=Path(__file__).parent
data=[json.loads(line) for line in (root/'live.jsonl').read_text().splitlines()]
assert [trial['seed'] for trial in data]==list(range(1000,1012))
rows=[]
for trial in data:
    a,b=[trial['result'][key][0] for key in ('rules','crew')]
    assert a['first']==b['first']
    row=dict(seed=trial['seed'],Wh=trial['wh'],calls=len(trial['calls']),tokens=b['tokens'])
    for name,event in [('rules',a),('crew',b)]:
        load=[0]*8
        for p,n,start in zip(trial['people'],event['lengths'],event['starts']):
            if n:
                assert p['minimum']<=n<=4 and p['earliest']<=start<=p['deadline']-n
                for t in range(start,start+n):load[t]+=100
        assert sum(load)<=4*trial['wh'] and max(load)<=trial['watts']
        row[name+'_served']=sum(map(bool,event['lengths']))
        row[name+'_full']=event['lengths'].count(4)
        row[name+'_minutes']=sum(event['lengths'])*15
    row['diff_pp']=25*(row['crew_served']-row['rules_served'])
    rows.append(row)
print(*[tuple(r.values()) for r in rows],sep='\n')
with (root/'households.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=rows[0])
    writer.writeheader()
    writer.writerows(rows)
print({k:sum(r[k] for r in rows) for k in list(rows[0])[2:]})
calls=[c for trial in data for c in trial['calls']]
print(set(c['model'] for c in calls))
inp=sum(c['usage']['prompt_tokens'] for c in calls)
out=sum(c['usage']['completion_tokens'] for c in calls)
print(inp,out,(inp*.15+out*.60)/1e6)
x=np.array([r['diff_pp'] for r in rows])
sd=x.std(ddof=1)
print('difference, standard deviation, 95% paired t interval',x.mean(),sd,x.mean()+np.array([-1,1])*2.200985*sd/math.sqrt(12))
# Monte Carlo approximation to noncentral t power. Paired household is the unit.
rng=np.random.default_rng(405)
upper=sd*math.sqrt(11/np.quantile(rng.chisquare(11,500000),.20))
for sigma in [sd,upper]:
    for delta in [10,5]:
        n=math.ceil((2.802*sigma/delta)**2)
        for size in range(max(3,n-1),n+9):
            denominator=np.sqrt(rng.chisquare(size-1,300000)/(size-1))
            t=rng.standard_normal(300000)/denominator
            power=np.mean(np.abs(t+math.sqrt(size)*delta/sigma/denominator)>np.quantile(abs(t),.95))
            if power>=.8:
                print('SD, target pp, pairs, power',sigma,delta,size,power)
                break
decisions=[(trial['people'][offer['id']-1]['minimum']*15,offer['authorized_minutes'],offer['ceiling']) for trial in data for offer in trial['result']['crew'][0]['decisions']]
print('Flexible, held at ceiling, chose floor:',sum(m<c for m,n,c in decisions),sum(m<c and n==c for m,n,c in decisions),sum(m<c and n==m for m,n,c in decisions))
print('Actual calls',len({c['id'] for c in calls}))
