"""

Run with:  streamlit run simple_dashboard.py
"""
import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()
ENGINE = create_engine(
    "postgresql+psycopg2://{user}:{pw}@{host}:{port}/{db}".format(
        user=os.getenv("POSTGRES_USER", "apdv"),
        pw=os.getenv("POSTGRES_PASSWORD", "apdv_password"),
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        db=os.getenv("POSTGRES_DB", "aviation_dw")))


@st.cache_data
def load_data():
    """Load the processed table once and cache it."""
    df = pd.read_sql("SELECT * FROM daily_airport_performance", ENGINE)
    df["flt_date"] = pd.to_datetime(df["flt_date"])
    return df


st.title("European Airport Traffic & Delay Explorer")
data = load_data()

# Sidebar: pick an airport (sorted by traffic so big hubs come first)
airport_order = (data.groupby("apt_name")["departures"]
                 .sum().sort_values(ascending=False).index)
airport = st.sidebar.selectbox("Airport", airport_order)
selected = data[data["apt_name"] == airport]

# Headline metrics
left, middle, right = st.columns(3)
left.metric("Days of data", f"{len(selected):,}")
middle.metric("Avg departures/day", f"{selected['departures'].mean():.0f}")
right.metric("Avg delay/departure",
             f"{selected['delay_per_departure'].mean():.2f} min")

st.subheader("Daily flights")
st.line_chart(selected.set_index("flt_date")["total_flights"])

st.subheader("Monthly average delay per departure (minutes)")
monthly_delay = (selected.groupby(selected["flt_date"].dt.to_period("M"))
                 ["delay_per_departure"].mean())
monthly_delay.index = monthly_delay.index.astype(str)
st.bar_chart(monthly_delay)
