"""Render a local, seekable animation from the verified negotiation trace."""
import json
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

def animate(people, event, wh, peak, policy="Recorded negotiation"):
    trace = {
        "policy": policy,
        "names": [r.name for r in people],
        "offers": event["first"],
        "duration": event["lengths"],
        "start": event["starts"],
        "messages": event["messages"],
        "load": event["load"],
        "wh": wh,
        "limit": peak,
        "minimum": event["thresholds"],
    }
    template = Path(__file__).with_name("studio.html").read_text()
    payload = json.dumps(trace).replace("<",r"\u003c")
    components.html(template.replace("__DATA__", payload),height=663, scrolling=True)
