from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "processed"

st.set_page_config(page_title="Bluestock Mutual Fund Analytics", layout="wide")
st.title("Bluestock Fintech — Mutual Fund Analytics Platform")

scorecard = pd.read_csv(DATA / "fund_scorecard.csv")
aum = pd.read_csv(DATA / "03_aum_by_fund_house.csv")
sip = pd.read_csv(DATA / "04_monthly_sip_inflows.csv")

tab1, tab2, tab3 = st.tabs(["Industry Overview", "Fund Scorecard", "SIP Trends"])

with tab1:
    st.subheader("AUM by Fund House")
    fig_aum = px.bar(aum, x="fund_house", y="aum_lakh_crore", color="fund_house", title="AUM (Lakh Crore)")
    st.plotly_chart(fig_aum, use_container_width=True)

with tab2:
    st.subheader("Fund Performance Scorecard")
    st.dataframe(scorecard, use_container_width=True)

with tab3:
    st.subheader("Monthly SIP Inflows")
    fig_sip = px.line(sip, x="month", y="sip_inflow_crore", markers=True, title="SIP Inflow (Crore)")
    st.plotly_chart(fig_sip, use_container_width=True)
