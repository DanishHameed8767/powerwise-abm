"""Supervisor presentation: show source observations alongside regenerated schedules."""
import csv
from pathlib import Path
import streamlit as st
from powerwise.evidence import ROOT, read_study, replay, summarize

def show_study():
    rows=read_study()
    totals,deltas,avg,low,high=summarize(rows)
    st.subheader('Does changing the resident agent change who gets power?')
    st.caption('Recorded live study · 24 matched synthetic households · GPT-4o mini via CrewAI · Offline playback · No API requests')
    st.write('Each resident asks for 60 minutes. A shorter session counts only if it reaches that person’s minimum. Both sides use the same opening schedule and physical solver.')
    a,b,c=st.columns(3)
    a.metric('Rules · useful service',f"{totals['rules'][0]} / 96")
    b.metric('CrewAI · useful service',f"{totals['crew'][0]} / 96")
    c.metric('CrewAI minus rules',f'{avg:+.2f} pp',help='Percentage-point difference averaged over 24 household pairs.')
    case,check=st.columns([2,1])
    seed=case.selectbox('Matched household',[r['seed'] for r in rows],help='2000 illustrates the tradeoff. 2003 needed no bargaining.')
    row=rows[seed-2000]
    if check.button('Verify all 24 pairs'):
        for record in rows:
            replay(record)
        st.success('48 schedules matched the archive.')
    st.caption(f"{row['wh']} Wh available   /   {row['watts']} W inverter   /   100 W per device   /   {len(row['calls'])} historical calls   /   IDs below follow submission order")
    rules,crew=replay(row)
    st.markdown("**How the same opening became two schedules**")
    decisions={o['id']:o for o in crew['decisions']}
    table=[]
    for i,resident in enumerate(row['people']):
        opening=rules['first'][i]*15
        minimum=resident['minimum']*15
        offer=decisions.get(i+1)
        table.append([f'R{i+1}',minimum,opening,min(opening,60) if not decisions else minimum,offer['authorized_minutes'] if offer else opening,15*rules['lengths'][i],15*crew['lengths'][i]])
    st.table([dict(zip(['Resident','Minimum','Opening','Rules floor','Crew floor','Rules final','Crew final'],r)) for r in table])
    st.caption('Minutes · A floor is the shortest authorized session. Final 0 means deferred. The opening stands when everyone accepts immediately.')
    if seed==2000:
        st.info('Follow R3 and R4. The rules allow 45 + 15 minutes. The crew insists on 60 + 30. Both schedules use all 200 Wh, but the crew serves one fewer person.')
    if not row['calls']:
        st.info('Everyone accepted immediately. This matched tie used no inference.')
    for col,arm,evt in zip(st.columns(2),['Rule-based residents','CrewAI · recorded GPT-4o mini'],[rules,crew]):
        with col:
            st.markdown('**'+arm+'**')
            st.write(f"{sum(map(bool,evt['lengths']))} served · {sum(evt['lengths'])*15} minutes · {sum(evt['load'])//4} Wh")
            with st.expander('Review offers · '+arm.split(' ')[0]):
                for turn,role,msg in evt['messages']:
                    who='R'+str([p['name'] for p in row['people']].index(role)+1) if role.isdigit() else role
                    st.caption(f'Round {turn} · {who}')
                    st.text(msg)
                st.caption("Numeric IDs in mediator statements refer to the original resident names, in order: "+', '.join(f"R{j+1} = {p['name']}" for j,p in enumerate(row['people'])))
    st.subheader('All 24 households · Table II')
    st.table([{'Policy':label,'Useful sessions':v[0],'Service rate':f'{v[0]/96:.2%}','Full hours':v[1],'Delivered minutes':v[2]} for label,v in zip(['Rules','CrewAI'],[totals['rules'],totals['crew']])])
    st.write(f"Rules served more in **{sum(x<0 for x in deltas)}** households, **{deltas.count(0)}** tied, and CrewAI served more in **{sum(x>0 for x in deltas)}**. Paired 95% interval: {low:.2f} to {high:.2f} percentage points.")
    st.caption('The test compares one prompted policy against minimum disclosure for one outage per household. Repeated-outage results below use only scripted agents.')
    st.download_button('Download 24 matched households',(ROOT/'comparison.csv').read_bytes(),'comparison.csv')
    with st.expander('Why counteroffers matter · offline study'):
        path=ROOT.parent/'negotiation'/'means.csv'
        with path.open() as file:
            base={r['policy']:r for r in csv.DictReader(file) if r['case']=='base'}
        st.table([{'Policy':label,'Useful service':f"{float(base[key]['service']):.2%}",'Full hour':f"{float(base[key]['full']):.2%}"} for key,label in [('refill','Refill'),('counter','Counteroffers'),('memory','Counteroffers with memory')]])
        st.write('These are 60 synthetic sequences of eight outages per policy. Counteroffers let an earlier acceptor release time. Memory can make a resident refuse a third reduction.')
