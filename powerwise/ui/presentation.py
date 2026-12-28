"""Two interactive steps for the simulator; no API clients or user database."""
import streamlit as st
from powerwise.ui.study_demo import show_study
from powerwise.ui.negotiation import show_negotiation

def present():
    st.markdown('<div style="font-size:24px;font-weight:750;color:#103248">⚡ PowerWise <span style="font-size:14px;font-weight:500;color:#567282"> / Outage simulator</span></div>', unsafe_allow_html=True)
    simulation,study=st.tabs(["Resident negotiation","Study replay"])
    with study:
        show_study()
    with simulation:
        show_negotiation("Presentation",presentation=True)
