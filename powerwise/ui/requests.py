"""Request forms, recorded agent messages and local explanations."""

import streamlit as st
from powerwise.scheduler import Activity, options
import uuid


def editor(session, hours):
    st.subheader("2. Who needs power?")
    st.caption(
        "Try the sample as it is, or open a request to change it. Changes take effect when you save the request."
    )
    tasks = session.seed["tasks"]
    if st.button("Start with an empty list"):
        session.seed["tasks"] = []
        session.revision = uuid.uuid4().hex
        session.pop("draft", None)
        st.rerun()
    for i, row in enumerate(tasks + [None]):
        r = row or dict(
            resident="",
            activity="",
            watts=60,
            minutes=30,
            earliest=0,
            deadline=hours * 60,
            priority=1,
            shorter=0,
            eco_watts=0,
            interruptible=False,
            approval=True,
        )
        label = (
            f"{r['resident']}  ·  {r['activity']}   —   {r['watts']} W for {r['minutes']} min   ·   {['','Flexible','Urgent','Essential'][r['priority']]}"
            if row
            else "＋ Add an activity"
        )
        with st.expander(label, expanded=not tasks):
            with st.form(session.revision + str(i)):
                a, b = st.columns(2)
                name = a.text_input("Who needs it?", r["resident"], placeholder="Sara")
                task = b.text_input(
                    "What will they do?", r["activity"], placeholder="Study with a lamp"
                )
                watts = a.number_input(
                    "Device power (watts)",
                    1,
                    100000,
                    r["watts"],
                    help="Read the W rating on the appliance. A laptop might draw 60 W.",
                )
                minutes = b.number_input(
                    "How many minutes?", 15, 1440, r["minutes"], 15
                )
                st.caption(
                    "Count from now in 15-minute steps. For the first hour, use 0 and 60."
                )
                c, d = st.columns(2)
                start = c.number_input(
                    "Can start after (minutes)", 0, 1425, r["earliest"], 15
                )
                end = d.number_input(
                    "Must finish by (minutes)", 15, 1440, r["deadline"], 15
                )
                priority = st.radio(
                    "How important is this?",
                    [1, 2, 3],
                    index=r["priority"] - 1,
                    format_func=lambda x: ["", "Flexible", "Urgent", "Essential"][x],
                    horizontal=True,
                )
                st.caption(
                    "Essential gets first consideration, then urgent. Flexible tasks share what remains."
                )
                split = st.checkbox(
                    "Allow pauses between 15-minute blocks", r["interruptible"]
                )
                st.markdown("**Optional compromises**")
                st.caption(
                    "Leave both at 0 to require the original request. Each alternative is considered separately."
                )
                e, f = st.columns(2)
                short = e.number_input(
                    "Shorter session (minutes)",
                    0,
                    1440,
                    r["shorter"],
                    15,
                    help="For example, allow 30 minutes instead of 60.",
                )
                eco = f.number_input(
                    "Lower power setting (watts)",
                    0,
                    100000,
                    r["eco_watts"],
                    help="Use only a setting the device supports.",
                )
                review = st.checkbox("Ask me before using a compromise", r["approval"])
                save = st.form_submit_button("Save request", type="primary")
                remove = st.form_submit_button("Remove request") if row else False
            if remove:
                tasks.pop(i)
            if save:
                try:
                    item = Activity(
                        resident=name.strip(),
                        activity=task.strip(),
                        watts=watts,
                        minutes=minutes,
                        earliest=start,
                        deadline=end,
                        priority=priority,
                        interruptible=split,
                        shorter=short,
                        eco_watts=eco,
                        approval=review,
                    )
                except ValueError:
                    st.error(
                        "Fill in both names. Check that start precedes finish and alternatives are smaller than the original values."
                    )
                    continue
                if row:
                    tasks[i] = item.model_dump()
                else:
                    tasks.append(item.model_dump())
            if remove or save:
                session.revision = uuid.uuid4().hex
                session.pop("draft", None)
                st.rerun()
    return tasks


def dialogue(outage, d):
    st.subheader("Planning conversation")
    if d["logs"]:
        st.caption(
            "Recorded agent replies in order. The schedule below is the verified decision."
        )
        turn = 0
        for role, msg in d["logs"]:
            if role == "Negotiator":
                turn += 1
            with st.chat_message("assistant", avatar="💬"):
                st.markdown(
                    "**"
                    + role
                    + "**"
                    + (f" · Round {turn}" if role == "Negotiator" else "")
                )
                st.write(msg["explanation"])
                for offer in msg.get("proposals", []):
                    i = offer["index"]
                    if 0 <= i < len(outage.tasks):
                        r = outage.tasks[i]
                        st.caption(f"{r.resident} · {r.activity} · {offer['mode']}")
    else:
        st.caption(
            "Local schedule explanation · generated from verified calculations without model calls"
        )
        st.chat_message("assistant", avatar="⚡").write(
            f'The household has {outage.budget} Wh available. The proposed schedule uses {sum(d["load"])/4:g} Wh. Peak demand is {max(d["load"])} W.'
        )
        for r, a, o in zip(outage.tasks, d["plan"], options(outage)):
            decision = (
                f"{len(a['slots'])*15} minutes at {o[a['mode']][0]} W"
                if a
                else "deferred because of competing requests"
                if o
                else "outside the available power, energy or time window"
            )
            st.chat_message("assistant", avatar="👤").write(
                f"{r.resident} requested {r.minutes} minutes for {r.activity}. The plan offers {decision}."
            )
    question = st.selectbox(
        "Ask about this decision",
        [
            "Choose a question",
            "Why was this activity deferred?",
            "How can I change the plan?",
            "What does the fairness score mean?",
        ],
    )
    if question.startswith("Why"):
        for r, a, o in zip(outage.tasks, d["plan"], options(outage)):
            if a:
                continue
            reasons = []
            if r.watts > outage.inverter:
                reasons.append("power exceeds the inverter rating")
            if r.watts * r.minutes > 60 * outage.budget:
                reasons.append("the full request exceeds the energy budget")
            if r.earliest + r.minutes > min(r.deadline, 60 * outage.hours):
                reasons.append("the original duration exceeds the time window")
            st.chat_message("assistant").write(
                r.resident
                + " · "
                + r.activity
                + " — "
                + (
                    "; ".join(reasons)
                    or "Other activities competed for these slots. Try moving the deadline or authorizing a shorter session."
                )
            )
        if all(d["plan"]):
            st.success(
                "Everyone received a slot. Check for shortened or lower-power sessions."
            )
    elif question.startswith("How"):
        st.chat_message("assistant").write(
            "Open the activity in step 2. Change the time or alternatives, save it and generate a new schedule. A rejected option is removed until you add it again."
        )
    elif question.startswith("What"):
        for name, (requested, served, streak) in d["ledger"].items():
            st.chat_message("assistant").write(
                f"{name} would receive {served} of {requested} eligible requests ({served/requested:.0%}). An accepted shorter session counts as one. Current denial streak: {streak}."
            )
    st.caption(
        "To counter an offer, reject it below or edit a request and generate another plan. Each AI run can incur charges."
    )
