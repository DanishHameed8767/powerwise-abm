from pathlib import Path
from dataclasses import asdict
import json,datetime,sys
from research.negotiation import events
from powerwise.crew_residents import paired,MODEL
from openai.resources.chat.completions import Completions
root=Path('runs/paired_mini')
log=root/'live.jsonl'
if log.exists():sys.exit('Already recorded')
calls=[]
real=Completions.create
def cap(self,**kw):
    assert kw['model']=='gpt-4o-mini' and len(calls)<48
    calls.append({})
    response=real(self,**kw)
    calls[-1]=dict(id=response.id,model=response.model,usage=response.usage.model_dump(),reply=response.choices[0].message.content)
    return response
Completions.create=cap
with log.open('x') as f:
    for seed in range(1000,1012):
        people,wh,watts=next(events(seed,'base'))
        start=len(calls)
        row=dict(seed=seed,people=people,wh=wh,watts=watts,utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        try:
            result=paired(people,wh,watts,1,'counter')
            a,b=result['rules'][0],result['crew'][0]
            assert a['first']==b['first']
            row['result']=result
            print(seed,a['lengths'],b['lengths'],b['calls'],b['tokens'],flush=True)
        except Exception as exc:
            row['error']=type(exc).__name__
            print(seed,type(exc).__name__,getattr(exc,'status_code',None),flush=True)
            break
        finally:
            row['calls']=calls[start:]
            f.write(json.dumps(row,default=asdict)+'\n')
            f.flush()
