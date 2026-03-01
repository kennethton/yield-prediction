"""page_dashboard.py"""

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import db

TABLE = "workspace.default.correct_yields_weather"


def render():
    st.title("🌾 Yield Prediction Dashboard")
    st.caption("Real-time agronomic intelligence from Databricks Serverless SQL")

    with st.sidebar:
        st.subheader("Connection")
        try:
            db.get_connection()
            st.success("✅ Databricks connected")
        except Exception as e:
            st.error(f"❌ {e}")

        st.divider()
        st.subheader("Filters")
        try:
            years_df = db.query(f"SELECT DISTINCT `Yield Year` FROM {TABLE} ORDER BY `Yield Year` DESC")
            years = [int(y) for y in years_df["Yield Year"].dropna().tolist()]
        except Exception:
            years = [2023, 2022, 2021]
        selected_year = st.selectbox("Yield Year", years)

    kpi_df = db.query(f"""
        SELECT
            `Commodity Name`                     AS crop,
            ROUND(AVG(`Yield Amount`), 1)        AS avg_yield,
            ROUND(AVG(`avg_precipitation`), 1)   AS avg_precip,
            COUNT(*)                             AS n_records,
            ROUND(AVG(`avg_temp_max`), 1)        AS avg_temp_max
        FROM {TABLE}
        WHERE `Yield Year` = {selected_year}
          AND `Yield Amount` IS NOT NULL
        GROUP BY `Commodity Name`
        ORDER BY avg_yield DESC
        LIMIT 6
    """)

    st.subheader("Season at a Glance")
    if kpi_df.empty:
        st.warning("No data found for the selected year.")
        return

    cols = st.columns(min(len(kpi_df), 3))
    for i, (_, row) in enumerate(kpi_df.iterrows()):
        cols[i % 3].metric(label=f"🌾 {row['crop']}", value=f"{row['avg_yield']}",
                           delta=f"{row['n_records']:,} records")

    st.divider()
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader(f"Avg Yield by Commodity — {selected_year}")
        fig = px.bar(kpi_df, x="crop", y="avg_yield", color="crop",
                     labels={"avg_yield": "Avg Yield", "crop": "Commodity"})
        fig.update_layout(showlegend=False, height=380, plot_bgcolor="white")
        st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.subheader(f"Yield Distribution — {selected_year}")
        dist_df = db.query(f"""
            SELECT `Commodity Name` AS crop, `Yield Amount` AS yield_amount
            FROM {TABLE}
            WHERE `Yield Year` = {selected_year} AND `Yield Amount` IS NOT NULL
            LIMIT 2000
        """)
        fig2 = px.box(dist_df, x="crop", y="yield_amount", color="crop",
                      labels={"yield_amount": "Yield Amount", "crop": "Commodity"})
        fig2.update_layout(showlegend=False, height=380, plot_bgcolor="white")
        st.plotly_chart(fig2, use_container_width=True)

    st.divider()
    st.subheader("Yield Trend Over Time")
    trend_df = db.query(f"""
        SELECT `Yield Year` AS year, `Commodity Name` AS crop,
               ROUND(AVG(`Yield Amount`), 2) AS avg_yield
        FROM {TABLE}
        WHERE `Yield Amount` IS NOT NULL
        GROUP BY `Yield Year`, `Commodity Name`
        ORDER BY year
    """)
    fig3 = px.line(trend_df, x="year", y="avg_yield", color="crop", markers=True,
                   labels={"avg_yield": "Avg Yield", "year": "Year", "crop": "Commodity"})
    fig3.update_layout(height=400, plot_bgcolor="white")
    st.plotly_chart(fig3, use_container_width=True)

    st.divider()
    st.subheader(f"Yield by State — {selected_year}")
    state_df = db.query(f"""
        SELECT `State Name` AS state, `Commodity Name` AS crop,
               ROUND(AVG(`Yield Amount`), 2) AS avg_yield,
               ROUND(AVG(`avg_precipitation`), 2) AS avg_precip,
               ROUND(AVG(`avg_temp_max`), 1) AS avg_temp_max,
               COUNT(*) AS n_counties
        FROM {TABLE}
        WHERE `Yield Year` = {selected_year} AND `Yield Amount` IS NOT NULL
        GROUP BY `State Name`, `Commodity Name`
        ORDER BY avg_yield DESC
        LIMIT 50
    """)
    st.dataframe(state_df, use_container_width=True, hide_index=True)
