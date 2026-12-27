"""A matched comparison. Streamlit reruns only read stored transcripts."""
import json
from dataclasses import asdict
import pandas as pd
import streamlit as st
from powerwise.crew_residents import MODEL, paired, project_key
from powerwise.residents import POLICIES


def compare(saved):
    home, people, mode, steps, wh, watts = saved
    st.subheader("Compare resident decisions")
    st.write(
        "Both sides start with identical offers. Residents can negotiate the shortest session they will accept. The same scheduler verifies both plans."
    )
    if mode not in ("counter", "memory"):
        st.info(
            "Choose Counteroffers or Counteroffers with memory above and run the resident simulation first."
        )
        return
    st.caption(
        f"Saved inputs · {POLICIES[mode]} · {wh} Wh · {watts} W · {', '.join(p.name for p in people)}. After editing, run the resident simulation to apply your changes."
    )
    rounds = st.number_input(
        "Outages to compare", 1, min(steps, 4), 1, key="pair-steps-" + str(saved)
    )
    signature = (saved, rounds)
    if st.session_state.get("pair_signature") != signature:
        st.session_state.pop("pair_output", None)
    st.caption(
        "Each side starts with empty history and records its own decisions. A valid opening offer is automatically accepted provisionally. Only counteroffers, reductions and withdrawals need an agent decision."
    )
    active = st.session_state.get("pair_output")
    if not active:
        st.info(
            f"Rule-based is free. GPT-4o mini can use up to {rounds*len(people)} paid OpenAI requests. The app sends numeric IDs, constraints, previous public offers and, in memory mode, the agent’s own history. Names stay here."
        )
        if st.button("Free preview · scripted holdouts"):
            with st.spinner("Replaying CrewAI tasks with scripted responses…"):
                try:
                    st.session_state.pair_output = paired(
                        people, wh, watts, rounds, mode, "preview"
                    )
                except Exception as exc:
                    st.error(f"Check CrewAI installation: {type(exc).__name__}")
                    return
            st.session_state.pair_signature = signature
            st.session_state.pair_source = "preview"
            st.rerun()
        st.caption(
            "Preview agents always insist on the longest allowed duration. This is a scripted example, not GPT output."
        )
        ready = bool(project_key())
        if not ready:
            st.warning(
                "Set OPENAI_API_KEY in the project's .env file to enable CrewAI."
            )
        consent = st.checkbox(
            "Allow paid GPT-4o mini calls for this comparison only",
            key="consent-" + str(signature),
        )
        if st.button(
            "Run CrewAI comparison", disabled=not consent or not ready, type="primary"
        ):
            with st.spinner(
                "Residents are negotiating. Each reply is checked before scheduling."
            ):
                try:
                    records = paired(people, wh, watts, rounds, mode)
                except Exception as exc:
                    st.error(
                        f"Comparison stopped ({type(exc).__name__}). Check the key, model access and provider limits. No local substitution. Earlier requests may have been billed."
                    )
                    return
                st.session_state.pair_source = "openai"
                st.session_state.pair_output = records
                st.session_state.pair_signature = signature
            st.rerun()
        return
    preview = st.session_state.pair_source == "preview"
    if preview:
        st.warning(
            "Scripted preview · CrewAI tasks with fixed decisions · no model generation or API calls. Clear to enable a new comparison."
        )
    left, right = st.columns(2)
    step = (
        left.select_slider("Replay paired outage", list(range(1, rounds + 1)))
        if rounds > 1
        else 1
    )
    crew = active["crew"]
    calls = 0 if preview else sum(r["calls"] for r in crew)
    right.caption(
        f"Entire run · {calls} OpenAI calls · {sum(r['tokens'] for r in crew):,} tokens · {sum(r['seconds'] for r in crew):.1f} s on the CrewAI side"
    )
    if not calls and not preview:
        st.info(
            "Every opening offer was feasible and acceptable. No inference took place."
        )
    st.caption(
        "Resident positions and authorizations are binding inputs to the scheduler. Model explanations are displayed only as commentary."
    )
    for col, (key, title) in zip(
        st.columns(2),
        [
            ("rules", "Rule-based residents"),
            (
                "crew",
                "CrewAI · Scripted preview" if preview else "CrewAI · GPT-4o mini",
            ),
        ],
    ):
        event = active[key][step - 1]
        with col:
            with st.container(border=True):
                st.subheader(title)
                st.write(
                    f"**{sum(map(bool,event['lengths']))} of {len(people)} served** · {sum(event['lengths'])*15} minutes · {sum(event['load'])//4} Wh"
                )
                for turn, role, line in event["messages"]:
                    st.caption(f"Round {turn}  /  {role}")
                    st.text(line)
    rows = []
    for i, p in enumerate(people):
        row = [p.name]
        for key in ["rules", "crew"]:
            event = active[key][step - 1]
            start = event["starts"][i]
            n = event["lengths"][i]
            row.append(f"{15*start}–{15*(start+n)} min" if n else "Deferred")
        row.append(
            15
            * (crew[step - 1]["lengths"][i] - active["rules"][step - 1]["lengths"][i])
        )
        rows.append(row)
    st.dataframe(
        pd.DataFrame(rows, columns=["Resident", "Rules", "CrewAI", "Difference (min)"]),
        hide_index=True,
        use_container_width=True,
    )
    totals = []
    for label, events in active.items():
        states = events[-1]["next_state"]
        count = len(people) * rounds
        totals.append(
            [
                label,
                sum(h.served for h in states) / count,
                min(h.served for h in states) / rounds,
                sum(h.minutes for h in states) / count,
                max(h.longest for h in states),
                sum(event["lengths"].count(4) for event in events) / count,
            ]
        )
    st.write("**Across all paired outages**")
    st.dataframe(
        pd.DataFrame(
            totals,
            columns=[
                "Method",
                "Service rate",
                "Lowest rate",
                "Minutes/request",
                "Longest denial run",
                "Full rate",
            ],
        ).round(3),
        hide_index=True,
        use_container_width=True,
    )
    export = dict(
        source=st.session_state.pair_source,
        model=None if preview else MODEL,
        residents=people,
        energy_wh=wh,
        inverter_w=watts,
        policy=mode,
        results=active,
    )
    st.download_button(
        "Export paired offers, responses and schedules",
        json.dumps(export, default=asdict, indent=2),
        "paired-negotiation.json",
    )
    if st.button("Clear comparison"):
        st.session_state.pop("pair_source", None)
        st.session_state.pop("pair_output", None)
        st.session_state.pop("pair_signature", None)
        st.rerun()
