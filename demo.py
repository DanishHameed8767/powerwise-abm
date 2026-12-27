"""Supervisor demonstration. Only local allocation and archived model responses."""
import os
os.environ.update(CREWAI_DISABLE_TELEMETRY='true',OTEL_SDK_DISABLED='true',CREWAI_TRACING_ENABLED='false',CREWAI_DISABLE_TRACING='true')
import streamlit as st
from powerwise.ui.theme import apply_theme
from powerwise.ui.presentation import present
st.set_page_config(page_title="PowerWise | Study demonstration",page_icon="⚡",layout="wide",initial_sidebar_state='collapsed')
apply_theme()
present()
