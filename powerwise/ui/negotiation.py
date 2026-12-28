"""Interactive replay of the same policy functions used in the paper."""
import streamlit as st
import pandas as pd
from powerwise.ui.scenario import encode, restore
from powerwise.residents import Resident, History, POLICIES, negotiate





def show_negotiation(home, presentation=False):
    if st.session_state.get("replay", (None,))[0] != home:
        sample = [Resident("Sara", 2, 0, 8), Resident("Ahmed", 4, 2, 8)]
        st.session_state.replay = (home, sample, "counter", 4, 150, 100)
    with st.expander("Edit household  ·  Residents, battery and outage settings"):
        restore(home)
        prefix=home+"-abm-"
        count = st.selectbox("Residents", [2, 3, 4, 5, 6],key="members-"+home)
        with st.container():
            st.markdown(
                """
    - **Available after reserve** is what the household can actually spend. At 150 Wh you have 90 device-minutes.
    - **Maximum simultaneous power** determines how many devices can overlap. At 100 W only one device runs at once.
    - **Minimum** is the shortest session worth accepting. **Earliest** counts minutes from the beginning of the outage.
    - **Essential** gives the request priority. It still has to fit the available energy and window.
    - **Number of outages** repeats the scenario. Select **Counteroffers with memory** and choose outage 3 to see Sara respond after two reductions.
    """
            )
        with st.form("bargain-" + home):
            a, b, c = st.columns(3)
            energy = a.number_input("Available after reserve (Wh)", 0, 800, 150, 25,key=prefix+"wh")
            peak = b.number_input("Maximum simultaneous power (W)", 0, 600, 100, 100,key=prefix+"peak")
            c.metric("Energy for all requests", f"{count*100} Wh")
            st.caption(
                "Keep the defaults for a 45 + 45 minute opening offer. Ahmed needs a full hour, so Sara can offer 30 minutes instead."
            )
            st.markdown("**Private preferences**")
            st.caption(
                "Minimum means the shortest useful session. The mediator only sees it when agents reveal it or when using the fully informed policy. Each hour can start within the two-hour window."
            )
            people = []
            for i in range(count):
                a, b, c, d = st.columns([2, 2, 2, 1])
                name = a.text_input(
                    f"Resident {i+1}", key=prefix+"name"+str(i), value= ["Sara", "Ahmed", "Ali", "Zara", "Bilal", "Noor"][i]
                ).strip()
                minutes = b.selectbox(
                    f"Minimum {i+1} (min)", key=prefix+"minimum"+str(i),options= [15, 30, 45, 60], index=[1, 3, 2, 0, 1, 2][i]
                )
                start = c.selectbox(
                    f"Earliest {i+1} (min)",key=prefix+"earliest"+str(i),options= [0, 15, 30, 45, 60], index=0 if i != 1 else 2
                )
                essential = d.checkbox(f"Essential {i+1}",key=prefix+"essential"+str(i))
                people.append(Resident(name, minutes // 15, start // 15, 8, essential))
            a, b = st.columns(2)
            mode = a.selectbox(
                "Conversation policy", list(POLICIES), index=3, key=prefix+"policy",format_func=POLICIES.get
            )
            steps = b.slider("Number of outages", 1, 12, 4,key=prefix+"outages")
            submit = st.form_submit_button("Run resident simulation", type="primary")
        if submit:
            if any(not p.name for p in people) or len(set(p.name for p in people)) != count:
                st.error("Give each resident a different name.")
                return
            st.session_state.replay = (home, people, mode, steps, energy, peak)
    saved = st.session_state.get("replay")
    if not saved or saved[0] != home:
        return
    _, people, mode, steps, energy, peak = saved
    if presentation:
        show_replay(saved)
        return
    replay, comparison = st.tabs(["Rule-based replay", "Rules vs CrewAI"])
    with comparison:
        from powerwise.ui.crew_comparison import compare
        compare(saved)
    with replay:
        show_replay(saved)


def show_replay(saved):
    _, people, mode, steps, energy, peak = saved
    from powerwise.ui.theater import animate

    strategy, outage = st.columns([3, 1])
    choice = strategy.radio("Play this outage", list(POLICIES.values()),
                            index=list(POLICIES).index(mode), horizontal=True,
                            key="strategy-" + str(saved))
    mode = next(k for k, title in POLICIES.items() if title == choice)
    index = outage.selectbox("Choose outage", range(1, steps + 1),
                             format_func=lambda n: f"{n} of {steps}", key="outage-" + str(saved))
    policies = {}
    for policy in POLICIES:
        state = [History() for _ in people]
        records = []
        for turn in range(steps):
            event = negotiate(people, state, energy, peak, policy)
            records.append(event)
            state = event["next_state"]
        policies[policy] = records
    selected = policies[mode][index - 1]
    animate(people, selected, energy, peak, POLICIES[mode])
    st.subheader("Negotiation replay")
    st.caption(f"{choice} · Rule-based residents each request 60 minutes at 100 W. The scheduler checks accepted offers against battery and power limits.")
    left, right = st.columns(2)
    left.download_button("Save household settings", encode((saved[0], people, mode, steps, energy, peak)),
                         "powerwise-settings.json", mime="application/json")
    timeline = pd.DataFrame({
        "Minute": [t * 15 for t in range(8)],
        "Demand W": selected["load"],
        "Remaining Wh": [energy - sum(selected["load"][:t+1])/4 for t in range(8)],
    })
    right.download_button("Download power timeline", timeline.to_csv(index=False), "power-timeline.csv")
    accepted = sum(n >= t for n, t in zip(selected["first"], selected["thresholds"]))
    a, b, c = st.columns(3)
    a.metric(
        "First offer meets minimum",
        f"{accepted} / {len(people)}"
        if mode not in ("direct", "informed")
        else "No offers",
    )
    b.metric(
        "Final requests served", f"{sum(map(bool,selected['lengths']))} / {len(people)}"
    )
    c.metric("Unused energy", f"{energy-sum(selected['load'])/4:g} Wh")
    if index > 1:
        with st.expander("What happened before this outage?"):
            earlier = policies[mode][index - 2]["next_state"]
            st.dataframe(
                pd.DataFrame(
                    [
                        [p.name, h.served, h.minutes, h.reductions, h.denials, t * 15]
                        for p, h, t in zip(people, earlier, selected["thresholds"])
                    ],
                    columns=[
                        "Name",
                        "Past sessions",
                        "Past minutes",
                        "Short streak",
                        "Denials in a row",
                        "Minimum now (min)",
                    ],
                ),
                hide_index=True,
            )
    left, right = st.columns([1.2, 1])
    with left:
        for turn, role, line in selected["messages"]:
            with st.chat_message(
                "assistant" if role in ("Scheduler", "Mediator") else "user",
                avatar="⚡" if role in ("Scheduler", "Mediator") else "👤",
            ):
                st.caption(f"Round {turn} · {role}")
                st.write(line)
    with right:
        st.markdown("**Confirmed time blocks**")
        st.caption(
            "Start and finish are minutes after power loss. Only the final schedule counts as delivered."
        )
        st.dataframe(
            pd.DataFrame(
                [
                    [
                        r.name,
                        f"{15*n} min",
                        f"{15*t}–{15*(t+n)}" if n else "Deferred",
                        h.reductions,
                    ]
                    for r, n, t, h in zip(
                        people,
                        selected["lengths"],
                        selected["starts"],
                        selected["next_state"],
                    )
                ],
                columns=["Resident", "Service", "Window", "Short streak"],
            ),
            hide_index=True,
        )
        st.bar_chart(
            pd.DataFrame(
                {"Load (W)": selected["load"]}, index=[f"{15*i} min" for i in range(8)]
            ),
            color="#008675",
            height=210,
        )
        st.caption(
            "With memory, two consecutive shortened sessions make a resident require a full hour next time. A denial resets the count."
        )
    st.subheader("Compare the same outages")
    st.caption(
        "These results cover every simulated outage above. Full means all 60 minutes. The lowest service rate belongs to the resident served least often."
    )
    rows = []
    for key, events in policies.items():
        end = events[-1]["next_state"]
        total = len(people) * steps
        rows.append(
            [
                POLICIES[key],
                sum(h.served for h in end) / total,
                min(h.served for h in end) / steps,
                sum(h.minutes for h in end) / total,
                sum(e["lengths"].count(4) for e in events) / total,
            ]
        )
    frame = pd.DataFrame(
        rows,
        columns=["Policy", "Served", "Lowest service", "Minutes per request", "Full"],
    )
    st.dataframe(
        frame.style.format(
            {
                "Served": "{:.1%}",
                "Lowest service": "{:.1%}",
                "Full": "{:.1%}",
                "Minutes per request": "{:.1f}",
            }
        ),
        hide_index=True,
        use_container_width=True,
    )
    with st.expander("How do the six policies differ?"):
        st.write(
            "Original requests require 60 minutes. One offer drops rejected sessions. Refill can reuse freed power for full hours. Counteroffers let residents reveal ranges and revise commitments. Memory changes the minimum after two consecutive reductions. The fully informed optimizer sees every base minimum immediately."
        )
        st.caption(
            "Essential coverage comes first. Ties favor more residents, then more minutes. Exact ties favor earlier entries. A compromise can also leave someone without a slot."
        )
    st.download_button(
        "Save conversation",
        "\n".join(
            f"Outage {j} · Round {t} · {role}: {line}"
            for j, event in enumerate(policies[mode], 1)
            for t, role, line in event["messages"]
        ),
        "discussion.txt",
    )
    st.download_button(
        "Download household comparison", frame.to_csv(index=False), "household.csv"
    )

    with st.expander("Paper results · 60 paired households per condition"):
        st.caption(
            "Measured offline. The paper shuffles request order and varies battery levels. The interactive example below keeps your entries fixed."
        )
        from pathlib import Path

        root = Path(__file__).resolve().parents[2] / "runs" / "negotiation"
        if (root / "means.csv").exists():
            data = pd.read_csv(root / "means.csv")
            condition = st.selectbox(
                "Study condition", sorted(data["case"].unique()), index=1
            )
            subset = data[data["case"] == condition].copy()
            subset["policy"] = subset["policy"].map(POLICIES)
            st.bar_chart(
                subset.set_index("policy")[["service", "full"]],
                stack=False,
                horizontal=True,
            )
            st.dataframe(
                subset[
                    [
                        "policy",
                        "service",
                        "full",
                        "minutes",
                        "minimum",
                        "streak",
                        "repeat",
                        "critical",
                    ]
                ].round(3),
                hide_index=True,
            )
            st.caption(
                "Service and full are fractions. Minimum is the least-served resident’s rate. Streak is the household’s longest denial run. Repeat counts back-to-back reductions. Critical is defined only in the essential case."
            )
        else:
            st.info(
                "Run python -m research.negotiation from the project folder to create the tables."
            )
