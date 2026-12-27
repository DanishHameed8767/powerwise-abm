"""Compare scheduling policies on the same sequence of battery readings."""

import json
from contextlib import closing
import streamlit as st
import pandas as pd
import plotly.express as px
from powerwise.scheduler import Outage
from powerwise.storage import connect, experiment


def show_lab(outage):
    st.subheader("Controlled outage sequences")
    st.caption(
        "Each model starts with empty history per trial. Both methods run locally."
    )
    modes = st.multiselect(
        "Configurations", ["M1", "M2"], default=["M1", "M2"]
    )
    budgets = st.text_input("Usable Wh sequence", "500, 400, 500, 360")
    repeats = st.number_input("Trials", 1, 50, 2)
    if st.button("Run comparison", disabled=not modes or not outage):
        try:
            seq = [
                Outage(**dict(outage.model_dump(), usable=int(x)))
                for x in budgets.split(",")
            ]
            with st.spinner("Running matched outages…"):
                experiment(seq, modes, repeats)
        except Exception as e:
            st.error("Trial interrupted: " + type(e).__name__)
    with closing(connect()) as db:
        runs = [
            x[0]
            for x in db.execute(
                "SELECT DISTINCT run FROM experiment_results ORDER BY rowid DESC"
            )
        ]
        if runs:
            run = st.selectbox("Recorded run", runs)
            df = pd.DataFrame(
                [
                    dict(model=m, trial=t, outage=j, **json.loads(r)["metrics"])
                    for m, t, j, r in db.execute(
                        "SELECT model,trial,step,result FROM experiment_results WHERE run=?",
                        (run,),
                    )
                ]
            )
            st.dataframe(
                df.groupby("model")
                .mean(numeric_only=True)
                .drop(columns=["trial", "outage"])
            )
            metric = st.selectbox("Compare", df.columns[3:])
            st.plotly_chart(
                px.line(
                    df,
                    x="outage",
                    y=metric,
                    color="model",
                    line_group="trial",
                    markers=True,
                ),
                use_container_width=True,
            )
            st.download_button(
                "Export observations", df.to_csv(index=False), "observations.csv"
            )
