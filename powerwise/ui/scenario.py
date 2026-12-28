"""Portable resident preferences. All visible time fields are in minutes."""
import json
import streamlit as st
from powerwise.residents import Resident, POLICIES


def encode(saved):
    _,people,mode,steps,wh,peak=saved
    return json.dumps(dict(version=1, policy=mode, outages=steps, wh=wh, peak=peak,
        residents=[dict(name=p.name,minimum=15*p.minimum,earliest=15*p.earliest,essential=p.essential)
                   for p in people]),ensure_ascii=False,indent=2)


def decode(data):
    record=json.loads(data)
    if not isinstance(record,dict) or record["version"]!=1 or record["policy"] not in POLICIES:
        raise ValueError("Unknown scenario")
    for field,low,high in [('outages',1,12),('wh',0,800),('peak',0,600)]:
        if type(record[field]) is not int or not low<=record[field]<=high:
            raise ValueError(field)
    residents=record['residents']
    if not isinstance(residents,list) or not 2<=len(residents)<=6:
        raise ValueError('Resident count')
    for p in residents:
        if not isinstance(p['name'],str) or not p['name'].strip() or type(p['essential'])!=bool:
            raise ValueError('Resident details')
        if type(p['minimum']) is not int or p['minimum'] not in (15,30,45,60):
            raise ValueError('Minimum')
        if type(p['earliest']) is not int or p['earliest'] not in (0,15,30,45,60):
            raise ValueError('Start')
    if len({p['name'].strip() for p in residents})!=len(residents):
        raise ValueError('Duplicate resident')
    return record


def restore(home):
    with st.container():
        upload=st.file_uploader("Choose a saved PowerWise scenario",type=['json'],key='upload-'+home)
        if st.button("Load settings",disabled=upload is None):
            try:
                if upload.size>64000:
                    raise ValueError('Too large')
                config=decode(upload.getvalue())
            except (KeyError,TypeError,ValueError,RecursionError):
                st.error("Choose a valid household settings file downloaded from this simulation.")
                return
            st.session_state['members-'+home]=len(config['residents'])
            for field in ['wh','peak','policy','outages']:
                st.session_state[home+'-abm-'+field]=config[field]
            for i,r in enumerate(config['residents']):
                for field in ['name','earliest','essential','minimum']:
                    st.session_state[home+'-abm-'+field+str(i)]=r[field]
            st.session_state.pop('replay',None)
            st.success('Loaded. Review the requests and click Run resident simulation.')
