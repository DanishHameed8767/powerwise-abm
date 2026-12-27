from pathlib import Path
import json,math,csv,collections
root=Path(__file__).resolve().parent
records=list(csv.DictReader((root/'comparison.csv').open()))
assert len(records)==24
assert [int(x['seed']) for x in records]==list(range(2000,2024))
for field in ['served','full','minutes']:
    diffs=[]
    for r in records:
        for policy in ('crew','rules'):
            mins=list(map(int,r[policy+'_allocation_min'].split()))
            assert len(mins)==4
            assert int(r[policy+'_'+field])=={'served':sum(bool(v) for v in mins),'full':mins.count(60),'minutes':sum(mins)}[field]
        diffs.append((int(r['crew_'+field])-int(r['rules_'+field]))*(.25 if field=='minutes' else 25))
    mean=sum(diffs)/24
    sd=math.sqrt(sum((x-mean)**2 for x in diffs)/23)
    half=2.06865761*sd/math.sqrt(24)
    print(field,mean,mean-half,mean+half,collections.Counter(diffs))
    if field=='served':
        n=sum(v!=0 for v in diffs)
        k=min(sum(v<0 for v in diffs),sum(v>0 for v in diffs))
        print('Exact two-sided sign test',min(1,2*sum(math.comb(n,i) for i in range(k+1))/2**n))
calls=[c for l in (root/'live.jsonl').read_text().splitlines() for c in json.loads(l)['calls']]
assert len(set(c['id'] for c in calls))==len(calls)==88
print('Cost (USD)',sum(15*c['usage']['prompt_tokens']+60*c['usage']['completion_tokens'] for c in calls)/100000000)
