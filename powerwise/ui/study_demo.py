"""Supervisor presentation: show source observations alongside regenerated schedules."""
import csv
from powerwise.evidence import replay_tasks
import re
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
    case,check=st.columns([2,1],vertical_alignment="bottom")
    seed=case.selectbox('Matched household',[r['seed'] for r in rows],help='2000 illustrates the tradeoff. 2003 needed no bargaining.')
    row=rows[seed-2000]
    if check.button('Verify all 24 pairs'):
        for record in rows:
            replay(record)
        st.success('48 schedules matched the archive.')
    st.caption(f"{row['wh']} Wh available   /   {row['watts']} W inverter   /   100 W per device   /   {len(row['calls'])} historical calls   /   IDs below follow submission order")
    rules,crew=replay(row)
    st.markdown("**How the same opening became two schedules**")
    from powerwise.ui.theater import animate
    from powerwise.residents import Resident
    with st.expander("Watch the matched negotiation"):
        arm = st.radio("Play a recorded policy", ["Rules","CrewAI"], horizontal=True)
        st.caption("Recorded decision replay. The player uses the same durations as the table below.")
        animate([Resident(**r) for r in row["people"]], rules if arm=="Rules" else crew, row["wh"], row["watts"])
    decisions={o['id']:o for o in crew['decisions']}
    table=[]
    for i,resident in enumerate(row['people']):
        opening=rules['first'][i]*15
        minimum=resident['minimum']*15
        offer=decisions.get(i+1)
        table.append([f'R{i+1}',minimum,opening,min(opening,60) if not decisions else minimum,offer['authorized_minutes'] if offer else opening,15*rules['lengths'][i],15*crew['lengths'][i]])
    st.table([dict(zip(['Resident','Minimum','Opening','Rules floor','Crew floor','Rules final','Crew final'],r)) for r in table])
    st.caption('Minutes · A floor is the shortest authorized session. Final 0 means deferred. The opening stands when everyone accepts immediately.')
    if row["calls"]:
        st.caption("This runs the installed CrewAI tasks using archived response codes. It does not ask GPT to generate new text.")
        if st.button("Replay recorded choices in CrewAI"):
            with st.spinner("Executing local CrewAI tasks with archived replies…"):
                count = replay_tasks(row)
            st.success(f"{count} CrewAI decisions reproduced · schedule matched · 0 new API calls")
    if seed==2000:
        st.info('Follow R3 and R4. The rules allow 45 + 15 minutes. The crew requires 60 + 30. Only 60 minutes remain after R1 takes an hour. Both schedules use all 200 Wh, but the crew serves one fewer person.')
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
                    if not role.isdigit():
                        mapping={p["name"]:f"R{j+1}" for j,p in enumerate(row["people"])}
                        msg=re.sub(r"^([0-3])(?=,|:| has )",lambda m:mapping[m[1]],msg)
                    st.text(msg)
                st.caption('Labels use submission order. Opening acceptances are automatic. Model explanations follow the separator. Only the numeric authorization changes the schedule.')
    with st.expander("Check the power limits"):
        st.caption("Rows show the start of each 15-minute slot. The inverter limits simultaneous power. Sum the eight readings and divide by four to get watt-hours.")
        st.table([{"Minute":j*15,"Rules (W)":a,"CrewAI (W)":b,"Limit (W)":row["watts"]} for j,(a,b) in enumerate(zip(rules["load"],crew["load"]))])
    st.subheader('All 24 households · Table II')
    st.table([{'Policy':label,'Useful sessions':v[0],'Service rate':f'{v[0]/96:.2%}','Full hours':v[1],'Delivered minutes':v[2]} for label,v in zip(['Rules','CrewAI'],[totals['rules'],totals['crew']])])
    st.write(f"Rules served more in **{sum(x<0 for x in deltas)}** households, **{deltas.count(0)}** tied, and CrewAI served more in **{sum(x>0 for x in deltas)}**. Paired 95% interval: {low:.2f} to {high:.2f} percentage points.")
    st.caption('The test compares one prompted policy against minimum disclosure for one outage per household. Repeated-outage results below use only scripted agents.')
    offers=[(o["authorized_minutes"],o["ceiling"]) for r in rows for o in r['result']['crew'][0]['decisions'] if 15*r["people"][o["id"]-1]["minimum"]<o["ceiling"]]
    st.info(f"Tradeoff: CrewAI delivered {totals['crew'][1]-totals['rules'][1]} more full hours but served {totals['rules'][0]-totals['crew'][0]} fewer requests. In {sum(x==y for x,y in offers)} of {len(offers)} flexible decisions the agent required the maximum permitted duration.")
    st.caption("Source: recorded OpenAI responses. CrewAI organizes one task for each resident decision. The mediator and physical scheduler use Python in both arms.")
    with st.expander("How is the result calculated?"):
        st.write("A useful session meets the private minimum. A full session lasts 60 minutes. Each household contributes one paired difference, so one extra person served changes that household’s score by 25 percentage points.")
        st.write("In the live study the opening is automatically accepted when useful. A resident can then insist on more than their minimum. The scheduler can defer any request but cannot shorten it below the authorized floor.")
        st.write("Two households (2003 and 2015) accepted all opening offers. The other 22 required four calls each. Source: 88 previously recorded decisions. One outage per seed cannot test fairness over time.")
    st.download_button('Download 24 matched households',(ROOT/'comparison.csv').read_bytes(),'comparison.csv')
    with st.expander('Why counteroffers matter · offline study'):
        path=ROOT.parent/'negotiation'/'means.csv'
        with path.open() as file:
            base={r['policy']:r for r in csv.DictReader(file) if r['case']=='base'}
        st.table([{'Policy':label,'Useful service':f"{float(base[key]['service']):.2%}",'Full hour':f"{float(base[key]['full']):.2%}"} for key,label in [('refill','Refill'),('counter','Counteroffers'),('memory','Counteroffers with memory')]])
        st.write('These are 60 synthetic sequences of eight outages per policy. Counteroffers let an earlier acceptor release time. Memory can make a resident refuse a third reduction.')
