"""Two interactive steps for the simulator; no API clients or user database."""
import streamlit as st
from powerwise.ui.study_demo import show_study
from powerwise.ui.negotiation import show_negotiation

def present():
    st.caption("POWERWISE    /    SUPERVISOR DEMO      •      OFFLINE")
    study,simulation=st.tabs(["Study replay","Resident negotiation"])
    with study:
        show_study()
    with simulation:
        show_negotiation("Presentation",presentation=True)
