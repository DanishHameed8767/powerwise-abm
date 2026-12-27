"""Read household settings and restore saved requests."""

import json, uuid
from contextlib import closing
import streamlit as st
from powerwise.storage import connect, state


def settings(session):
    st.title("⚡ PowerWise AI")
    st.caption("HOUSEHOLD SIMULATOR")
    home = st.text_input(
        "Household ID",
        "Home",
        help="Use a new name such as Practice to keep example outages separate. Reuse that name for future outages.",
    ).strip()
    if not home:
        st.info("Enter a household name to load or start a simulation.")
        st.stop()
    with closing(connect()) as db:
        version, history = state(db, home)
        record = db.execute(
            "SELECT profile FROM households WHERE id=?", (home,)
        ).fetchone()
    if session.get("home") != home:
        session.home = home
        session.seed = (
            json.loads(record[0])
            if record
            else dict(
                usable=500,
                reserve=100,
                inverter=600,
                hours=2,
                tasks=[
                    dict(
                        resident=name,
                        activity=task,
                        watts=watts,
                        minutes=60,
                        earliest=0,
                        deadline=120,
                        priority=priority,
                        interruptible=False,
                        shorter=shorter,
                        eco_watts=0,
                        approval=True,
                    )
                    for name, task, watts, priority, shorter in [
                        ("Ali", "Exam", 180, 3, 0),
                        ("Sara", "Work", 120, 1, 30),
                        ("Ahmed", "Revision", 120, 1, 30),
                        ("Household", "Lighting", 100, 3, 0),
                    ]
                ],
            )
        )
        session.revision = uuid.uuid4().hex
        session.messages = []
        session.pop("pending", None)
        session.pop("draft", None)
    seed = session.seed
    st.caption("Settings below apply to Outage workspace and Research lab. Resident negotiation uses its own power settings.")
    st.subheader("1. Set the outage")
    st.caption(
        "Use the example values for a first run. Wh measures stored energy. W limits what can run together."
    )
    hints = dict(
        usable="Energy remaining before reserve. Example: 500 Wh can supply 100 W for five hours.",
        reserve="Energy to keep untouched. Set 0 if already deducted.",
        inverter="Maximum watts that can run at once. Read the continuous rating.",
        hours="How long until grid power returns?",
    )
    values = {
        k: st.number_input(label, low, high, seed[k], help=hints[k], key=home + k)
        for k, label, low, high in [
            ("usable", "Usable output · Wh", 0, 1000000),
            ("reserve", "Protected reserve · Wh", 0, 1000000),
            ("inverter", "Inverter · W", 1, 100000),
            ("hours", "Remaining outage · hours", 1, 24),
        ]
    }
    mode = st.selectbox(
        "Scheduling method",
        ["M2", "M1"],
        format_func=lambda x: x
        + " · "
        + dict(
            M2="Fair optimizer",
            M1="Fixed priority",
            M3="Single agent",
            M4="Crew without history",
            M5="PowerWise AI",
        )[x],
    )
    st.caption(
        "Appliance planner · M2 uses household history. M1 follows submission order within priority."
    )
    if st.button("Grid restored · clear proposal"):
        session.pop("draft", None)
        session.revision = uuid.uuid4().hex
        st.rerun()

    return home, version, history, values, mode
