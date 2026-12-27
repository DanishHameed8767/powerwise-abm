"""Streamlit entry point. Start from the project root with streamlit run app.py."""

import streamlit as st
from powerwise.ui.study_demo import show_study
from powerwise.ui.sidebar import settings
from powerwise.ui.theme import apply_theme
from powerwise.ui.workspace import show_workspace
from powerwise.ui.history import show_history
from powerwise.ui.lab import show_lab
from powerwise.ui.negotiation import show_negotiation

st.set_page_config(page_title="PowerWise AI", page_icon="⚡", layout="wide")
apply_theme()

with st.sidebar:
    home, version, history, values, mode = settings(st.session_state)
st.title("PowerWise · Household decisions")
st.caption(f"{home}   /   Simulation   /   {version} completed outages")
study, negotiation, workspace, ledger, research = st.tabs(
    ["Study replay", "Resident negotiation", "Outage workspace", "Fairness & history", "Research lab"]
)

with study:
    show_study()
with negotiation:
    show_negotiation(home)
with workspace:
    outage = show_workspace(st.session_state, home, version, history, values, mode)
with ledger:
    show_history(home, history)
with research:
    show_lab(outage)
