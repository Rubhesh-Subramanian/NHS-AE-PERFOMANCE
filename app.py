"""Interactive dashboard:  streamlit run app.py -- data/raw"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

from nhs_ae.load import load_folder
from nhs_ae.metrics import funnel, national_series

st.set_page_config(page_title="A&E four-hour performance", layout="wide")
data_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw")


@st.cache_data
def data() -> pd.DataFrame:
    return load_folder(data_dir)


df = data()
st.title("NHS England: A&E four-hour performance (Type 1)")

series = national_series(df)
last = series.iloc[-1]
c1, c2, c3 = st.columns(3)
c1.metric(f"England, {last['month']:%b %Y}", f"{last['pct_within_4h']:.1%}")
c2.metric("Type 1 attendances", f"{last['attendances']:,.0f}")
c3.metric("Waited over 4 hours", f"{last['over_4h']:,.0f}")
st.line_chart(series.set_index("month")[["pct_within_4h", "rolling_12m"]])

st.subheader("Compare trusts (last 3 months)")
f = funnel(df)
status = st.multiselect("Status", sorted(f["status"].unique()), default=sorted(f["status"].unique()))
st.dataframe(f[f["status"].isin(status)][["org_name", "attendances", "pct_within_4h", "status"]],
             hide_index=True, use_container_width=True)

trust = st.selectbox("Trust trend", sorted(df["org_name"].unique()))
t = df[df["org_name"] == trust].assign(pct=lambda d: 1 - d["over_4h"] / d["attendances"])
st.line_chart(t.set_index("month")["pct"])
