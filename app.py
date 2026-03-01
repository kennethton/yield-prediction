"""
Yield Prediction App — Databricks Serverless SQL + Streamlit (flat structure)
"""

import sys
import os

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import streamlit as st

st.set_page_config(
    page_title="Yield Predictor",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.sidebar.title("🌾 Yield Predictor")
st.sidebar.caption("Powered by Databricks Serverless SQL")

page = st.sidebar.radio(
    "Navigate",
    ["Dashboard", "Forecast & Prediction", "Early Warnings", "Data Explorer"],
)

if page == "Dashboard":
    import page_dashboard as p; p.render()
elif page == "Forecast & Prediction":
    import page_forecast as p; p.render()
elif page == "Early Warnings":
    import page_warnings as p; p.render()
elif page == "Data Explorer":
    import page_data_explorer as p; p.render()
