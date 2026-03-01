"""page_warnings.py"""

import streamlit as st
import pandas as pd
import plotly.express as px
import db

TABLE = "workspace.default.correct_yields_weather"


def render():
    st.title("🚨 Early Warning System")
    st.caption("Yield risk insights for agronomists — based on precipitation, temperature, and historical yield")

    with st.sidebar:
        st.subheader("Filters")
        try:
            years_df = db.query(f"SELECT DISTINCT `Yield Year` FROM {TABLE} ORDER BY `Yield Year` DESC")
            years = [int(y) for y in years_df["Yield Year"].dropna().tolist()]
        except Exception:
            years = [2023, 2022, 2021]
        selected_year = st.selectbox("Yield Year", years)

        try:
            crops_df = db.query(f"SELECT DISTINCT `Commodity Name` FROM {TABLE} ORDER BY `Commodity Name`")
            crops = crops_df["Commodity Name"].tolist()
        except Exception:
            crops = []
        selected_crops = st.multiselect("Commodity", crops, default=crops[:3] if crops else [])

    if not selected_crops:
        st.info("Select at least one commodity from the sidebar.")
        return

    crop_filter = "', '".join(selected_crops)
    df = db.query(f"""
        SELECT
            `State Name`        AS state,
            `County Name`       AS county,
            `Commodity Name`    AS crop,
            `Yield Amount`      AS yield_amount,
            `avg_precipitation` AS precipitation,
            `avg_temp_max`      AS temp_max,
            `avg_temp_min`      AS temp_min,
            `latitude`          AS lat,
            `longitude`         AS lon
        FROM {TABLE}
        WHERE `Yield Year` = {selected_year}
          AND `Yield Amount` IS NOT NULL
          AND `Commodity Name` IN ('{crop_filter}')
        LIMIT 5000
    """)

    if df.empty:
        st.warning("No data for selected filters.")
        return

    hist_df = db.query(f"""
        SELECT `Commodity Name` AS crop, ROUND(AVG(`Yield Amount`), 2) AS hist_avg
        FROM {TABLE}
        WHERE `Yield Amount` IS NOT NULL
        GROUP BY `Commodity Name`
    """)
    hist_map = dict(zip(hist_df["crop"], hist_df["hist_avg"]))

    df["hist_avg"]  = df["crop"].map(hist_map)
    df["pct_delta"] = ((df["yield_amount"] - df["hist_avg"]) / df["hist_avg"] * 100).round(1)

    def risk_level(pct):
        if pct >= -5:  return "Low"
        if pct >= -15: return "Moderate"
        if pct >= -25: return "High"
        return "Critical"

    df["risk_level"] = df["pct_delta"].apply(risk_level)

    counts = df["risk_level"].value_counts()
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("🔴 Critical", counts.get("Critical", 0))
    r2.metric("🟠 High",     counts.get("High", 0))
    r3.metric("🟡 Moderate", counts.get("Moderate", 0))
    r4.metric("🟢 Low",      counts.get("Low", 0))

    st.divider()

    palette = {"Critical": "#e63946", "High": "#f4a261", "Moderate": "#e9c46a", "Low": "#2a9d8f"}
    st.subheader("Yield vs. Precipitation by Risk Level")
    fig = px.scatter(df, x="precipitation", y="yield_amount", color="risk_level",
                     color_discrete_map=palette,
                     hover_data=["state", "county", "crop", "pct_delta"],
                     labels={"precipitation": "Avg Precipitation", "yield_amount": "Yield Amount"},
                     opacity=0.7)
    fig.update_layout(height=420, plot_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True)

    st.divider()
    st.subheader("County-Level Alerts")

    for risk in ["Critical", "High", "Moderate", "Low"]:
        subset = df[df["risk_level"] == risk].sort_values("pct_delta").head(10)
        total  = len(df[df["risk_level"] == risk])
        if subset.empty:
            continue
        with st.expander(f"{risk} Risk — {total:,} records", expanded=(risk in ["Critical", "High"])):
            for _, row in subset.iterrows():
                c1, c2, c3, c4 = st.columns(4)
                c1.markdown(f"**{row['county']}, {row['state']}**")
                c2.metric("Yield", f"{row['yield_amount']:.1f}")
                c3.metric("vs Hist. Avg", f"{row['pct_delta']:+.1f}%")
                c4.metric("Precip", f"{row['precipitation']}" if pd.notna(row["precipitation"]) else "N/A")
                if risk == "Critical":
                    st.error(f"⚠️ Yield is {abs(row['pct_delta']):.0f}% below historical average — immediate review recommended.")
                elif risk == "High":
                    st.warning(f"⚠️ Yield is {abs(row['pct_delta']):.0f}% below average — schedule agronomist visit.")
                st.divider()

    st.subheader("📋 Recommended Actions")
    if counts.get("Critical", 0): st.error(f"🔴 {counts['Critical']} Critical: Immediate intervention — check irrigation, soil health, pest pressure.")
    if counts.get("High", 0):     st.warning(f"🟠 {counts['High']} High: Schedule site visits within 7 days. Evaluate supplemental inputs.")
    if counts.get("Moderate", 0): st.info(f"🟡 {counts['Moderate']} Moderate: Monitor closely — re-assess after next precipitation event.")
    if counts.get("Low", 0):      st.success(f"🟢 {counts['Low']} Low: On track with historical averages.")
