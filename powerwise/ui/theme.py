"""Appearance shared by all dashboard tabs."""
import streamlit as st


def apply_theme():
    st.markdown(
        """<style>
    [data-testid=stHeader]{background:transparent;height:0}
    .stApp{background:#f4f7fb;color:#152e44}
    [data-testid=stSidebar]{background:#102b40}
    [data-testid=stSidebar] :is(p,h1,h2,h3,small,label){color:#e1faf6}
    [data-testid=stMetric]{background:white;border:1px solid #dce7ed;border-radius:16px;padding:16px}
    h1,h2,h3{letter-spacing:-.04em}
    
    [data-testid=stMainBlockContainer]{padding:1rem 3.5vw 3rem;max-width:1440px}
    [data-testid=stSidebarUserContent]{padding-top:2.8rem}
    [data-testid=stSidebar] [data-testid=stCaptionContainer] p{color:#bdd5e3}
    [data-testid=stSidebar] button[kind=secondary] p{color:#102b40}
    [data-testid=stSidebar] h1{font-size:1.45rem}
    [data-testid=stMetricValue]{font-size:1.75rem;font-weight:600}
    [data-testid=stMetric]{padding:12px 16px;border-radius:12px;box-shadow:0 2px 5px #102b4006}
    [data-testid=stMain] h1{font-size:clamp(1.65rem,3vw,2.2rem);padding-bottom:.25rem}
    h3{font-size:1.2rem;padding:.4rem 0 .1rem}
    [data-testid=stVerticalBlock]{gap:.78rem}
    @media(max-width:760px){[data-testid=stMainBlockContainer]{padding-inline:1rem}[data-testid=stHorizontalBlock]:has([data-testid=stMetric])>div{min-width:45%;flex:1}}
    </style>""",
        unsafe_allow_html=True,
    )
