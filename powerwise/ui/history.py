"""Display completed outages and resident satisfaction."""

import json
from contextlib import closing
import streamlit as st
import pandas as pd
import plotly.express as px
from powerwise.storage import connect


def show_history(home, history):
    st.subheader("Eligible activity satisfaction")
    if history:
        df = pd.DataFrame(
            [[k, r, c, r - c, c / r, t] for k, (r, c, t) in history.items()],
            columns=[
                "Resident",
                "Requested",
                "Completed",
                "Debt",
                "Satisfaction",
                "Denial streak",
            ],
        )
        st.plotly_chart(
            px.bar(
                df,
                x="Resident",
                y="Satisfaction",
                range_y=[0, 1],
                color_discrete_sequence=["#008d79"],
            ),
            use_container_width=True,
        )
        st.dataframe(df, hide_index=True)
    else:
        st.info("Complete an outage to start the ledger.")
    with closing(connect()) as db:
        for stamp, v, scenario, res in db.execute(
            "SELECT start,version,scenario,result FROM outage_events WHERE home=? ORDER BY version DESC",
            (home,),
        ):
            with st.expander(f"Outage {v} · {stamp} UTC"):
                st.json(json.loads(scenario))
                st.json(json.loads(res))
