"""Collect requests, generate a draft, then record only approved schedules."""

import uuid
import streamlit as st
import pandas as pd
import plotly.express as px
from powerwise.scheduler import Outage, options
from powerwise.planner import plan
from powerwise.storage import commit
from powerwise.ui.requests import editor, dialogue


def review(session, outage, home, version):
    draft = session.draft
    if draft["fallback"]:
        st.warning("Agent unavailable. Verified local fallback shown.")
    dialogue(outage, draft)
    st.subheader("4. Review your schedule")
    st.caption(
        "Each time marks the start of a 15-minute block. Accept each change or reject it to replan. Approval records a simulated outage."
    )
    st.write(
        f"{sum(draft['load'])/4:g} Wh allocated · {outage.budget-sum(draft['load'])/4:g} Wh left · {draft['metrics']['rounds']} negotiation rounds"
    )

    def clock(t):
        return f"{t//4:02d}:{t%4*15:02d}"

    labels = {"full": "Full request", "short": "Shorter session", "eco": "Lower power"}
    rows = []
    approved = True
    for i, (r, o, a) in enumerate(zip(outage.tasks, options(outage), draft["plan"])):
        status = (
            labels[a["mode"]]
            if a
            else "Deferred"
            if o
            else "Outside physical limits or window"
        )
        slots = a["slots"] if a else []
        rows.append(
            [
                r.resident,
                r.activity,
                status,
                ", ".join(clock(t) for t in slots),
                o[a["mode"]][0] * len(slots) / 4 if a else 0,
            ]
        )
        if a and a["mode"] != "full":
            left, right = st.columns(2)
            if r.approval:
                approved &= left.checkbox(
                    f"Accept {r.resident} · {r.activity} · {status}",
                    key=session.event + str(i),
                )
            if right.button("Reject " + status, key="reject" + str(i)):
                session.seed["tasks"] = outage.model_dump()["tasks"]
                session.seed["tasks"][i][
                    "shorter" if status == "short" else "eco_watts"
                ] = 0
                session.revision = uuid.uuid4().hex
                session.pop("draft")
                st.rerun()
    st.caption(
        "Deferred means another request took the available capacity. Outside physical limits or window means the request cannot fit even on its own."
    )
    st.dataframe(
        pd.DataFrame(
            rows, columns=["Resident", "Activity", "Decision", "Slot starts", "Wh"]
        ),
        hide_index=True,
        use_container_width=True,
    )
    fig = px.bar(
        x=[clock(t) for t in range(len(draft["load"]))],
        y=draft["load"],
        labels={"x": "Time since outage", "y": "Watts"},
        color_discrete_sequence=["#00a88b"],
    )
    fig.add_hline(y=outage.inverter, line_dash="dot", annotation_text="Inverter")
    st.plotly_chart(fig, use_container_width=True)
    st.write(
        "Essential activities and urgent deadlines take precedence. "
        + (
            "Comparable requests use projected resident satisfaction and denial streaks."
            if session.draft["mode"] in ["M2", "M3", "M5"]
            else "History is excluded from this policy."
        )
    )
    st.write("Projected ledger · requested, completed, consecutive denials")
    st.dataframe(
        pd.DataFrame(
            [[n, *v] for n, v in draft["ledger"].items()],
            columns=["Resident", "Eligible", "Served", "Consecutive denials"],
        ),
        hide_index=True,
    )
    if not approved:
        st.info("Check each compromise above to unlock approval.")
    if st.button(
        "Approve and simulate completion", type="primary", disabled=not approved
    ):
        commit(home, session.event, version, outage, draft)
        session.seed = outage.model_dump()
        session.pop("draft")
        session.messages = []
        session.pop("pending", None)
        st.rerun()


def show_workspace(session, home, version, history, values, mode):
    st.info(
        "First visit? Keep the example settings, open any activity to see its details, then choose Generate schedule below. The default planner runs locally."
    )
    cols = st.columns(4)
    for col, label, val in zip(
        cols,
        ["Available energy", "Protected reserve", "Inverter ceiling", "Outage horizon"],
        [
            str(max(0, values["usable"] - values["reserve"])) + " Wh",
            str(values["reserve"]) + " Wh",
            str(values["inverter"]) + " W",
            str(values["hours"]) + " h",
        ],
    ):
        col.metric(label, val)
    # The ABM edition accepts manual requests only.
    tasks = editor(session, values["hours"])
    if not tasks:
        st.info("Add a request to continue.")
    elif values["reserve"] >= values["usable"]:
        st.warning("No energy remains after the reserve. Check the battery settings.")
    try:
        outage = Outage(**values, tasks=tasks) if tasks else None
    except ValueError:
        st.warning("Check the outage settings and activity windows.")
        outage = None
    if outage:
        signature = (home, version, outage.model_dump_json(), mode)
        if session.get("signature") != signature:
            session.pop("draft", None)
        demand = sum(r.minutes * r.watts for r in outage.tasks) / 60
        st.subheader("3. Check the energy budget")
        st.write(
            f"Original demand **{demand:g} Wh** · Energy shortfall **{max(0,demand-outage.budget):g} Wh**"
        )
        if st.button("Generate schedule", type="primary", disabled="draft" in session):
            with st.spinner("Checking constraints and resolving requests…"):
                session.draft = plan(outage, history, mode)
                session.signature = signature
                session.event = uuid.uuid4().hex
            st.rerun()
        if "draft" in session:
            review(session, outage, home, version)
    return outage
