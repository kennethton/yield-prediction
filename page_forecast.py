"""page_forecast.py"""

import streamlit as st
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
import db
from yield_model import predict_yield, sensitivity_analysis, WeatherFeatures, CROP_PARAMS

TABLE = "workspace.default.correct_yields_weather"


def render():
    st.title("📊 Forecast & Yield Prediction")
    st.caption("Monte-Carlo uncertainty quantification — informed by your Databricks data")

    with st.sidebar:
        st.subheader("🌱 Crop Selection")
        try:
            crops_df = db.query(f"SELECT DISTINCT `Commodity Name` AS crop FROM {TABLE} ORDER BY crop")
            db_crops = crops_df["crop"].tolist()
        except Exception:
            db_crops = list(CROP_PARAMS.keys())

        crop_label = st.selectbox("Commodity", db_crops)

        model_crop = "corn"
        for mc in CROP_PARAMS:
            if mc.lower() in crop_label.lower():
                model_crop = mc
                break
        st.caption(f"Model: `{model_crop}`")

        try:
            hist = db.query(f"""
                SELECT ROUND(AVG(`Yield Amount`), 2) AS hist_avg
                FROM {TABLE}
                WHERE `Commodity Name` = '{crop_label}' AND `Yield Amount` IS NOT NULL
            """)
            hist_avg = float(hist["hist_avg"].iloc[0]) if not hist.empty else None
        except Exception:
            hist_avg = None

        st.divider()
        st.subheader("🌦️ Weather Inputs")
        p = CROP_PARAMS[model_crop]
        gdd        = st.slider("GDD Accumulated", 0, int(p["optimal_gdd"] * 1.2), int(p["optimal_gdd"] * 0.7))
        rainfall   = st.slider("Seasonal Rainfall (mm)", 0, int(p["rain_optimal_mm"] * 1.5), int(p["rain_optimal_mm"] * 0.8))
        rain_30yr  = st.number_input("30-yr Avg Rainfall (mm)", value=int(p["rain_optimal_mm"]))
        avg_temp   = st.slider("Avg Temperature (°C)", 5, 40, 22)
        heat_days  = st.slider("Heat Stress Days", 0, 20, 2)
        frost_days = st.slider("Frost Risk Days", 0, 7, 0)
        drought    = st.slider("Drought Index", 0.0, 1.0, 0.2, step=0.05)
        solar      = st.slider("Solar Radiation (MJ/m²/day)", 5.0, 25.0, 18.0, step=0.5)
        n_sims     = st.select_slider("Monte-Carlo Sims", [1000, 5000, 10000, 50000], value=5000)

    weather = WeatherFeatures(
        avg_temp_c=avg_temp, gdd_accumulated=gdd, rainfall_mm=rainfall,
        rainfall_deficit_mm=max(0, rain_30yr - rainfall),
        heat_stress_days=heat_days, frost_risk_days=frost_days,
        drought_index=drought, solar_radiation_mj=solar,
    )
    pred = predict_yield(model_crop, weather, n_simulations=n_sims)
    base = hist_avg if hist_avg else pred.base_yield
    pct_vs_hist = (pred.predicted_yield - base) / base * 100 if base else 0

    risk_icon = {"Low": "🟢", "Moderate": "🟡", "High": "🟠", "Critical": "🔴"}
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Predicted Yield", f"{pred.predicted_yield:.1f}", f"{pct_vs_hist:+.1f}% vs hist. avg")
    c2.metric("Uncertainty (P10–P90)", f"{pred.p10:.1f} – {pred.p90:.1f}")
    c3.metric("Risk Level", f"{risk_icon.get(pred.risk_level,'')} {pred.risk_level}")
    c4.metric("Historical Avg (DB)", f"{base:.1f}" if base else "N/A")

    st.divider()
    col_left, col_right = st.columns([3, 2])

    with col_left:
        st.subheader("Historical Yield Trend + Prediction")
        trend_df = db.query(f"""
            SELECT `Yield Year` AS year, ROUND(AVG(`Yield Amount`), 2) AS avg_yield
            FROM {TABLE}
            WHERE `Commodity Name` = '{crop_label}' AND `Yield Amount` IS NOT NULL
            GROUP BY `Yield Year` ORDER BY year
        """)
        fig = go.Figure()
        if not trend_df.empty:
            fig.add_trace(go.Scatter(x=trend_df["year"], y=trend_df["avg_yield"],
                                     mode="lines+markers", name="Historical Avg",
                                     line=dict(color="steelblue", width=2)))
        next_year = int(trend_df["year"].max()) + 1 if not trend_df.empty else 2025
        fig.add_trace(go.Scatter(
            x=[next_year], y=[pred.predicted_yield], mode="markers", name="Prediction",
            marker=dict(color="green", size=14, symbol="star"),
            error_y=dict(type="data", array=[pred.p90 - pred.predicted_yield],
                         arrayminus=[pred.predicted_yield - pred.p10], visible=True)))
        fig.add_hline(y=base, line_dash="dash", line_color="gray", annotation_text="Hist. avg")
        fig.update_layout(height=400, plot_bgcolor="white", xaxis_title="Year", yaxis_title="Avg Yield")
        st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.subheader("Scenario Summary")
        st.dataframe(pred.scenario_table, hide_index=True, use_container_width=True)
        if pred.warnings:
            st.subheader("⚠️ Warnings")
            for w in pred.warnings:
                st.warning(w)

    st.divider()
    st.subheader("🔍 Sensitivity Analysis")
    sweep_var = st.selectbox("Sweep variable", ["rainfall_mm", "heat_stress_days", "drought_index"],
                              format_func=lambda x: x.replace("_", " ").title())
    sens_df = sensitivity_analysis(model_crop, weather, variable=sweep_var)

    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(x=sens_df[sweep_var], y=sens_df["p90"], mode="lines", name="P90",
                               line=dict(color="royalblue", dash="dot")))
    fig2.add_trace(go.Scatter(x=sens_df[sweep_var], y=sens_df["p10"], mode="lines", name="P10",
                               line=dict(color="red", dash="dot"),
                               fill="tonexty", fillcolor="rgba(200,100,100,0.1)"))
    fig2.add_trace(go.Scatter(x=sens_df[sweep_var], y=sens_df["median"], mode="lines", name="Predicted",
                               line=dict(color="green", width=2.5)))
    fig2.add_vline(x=getattr(weather, sweep_var), line_color="black", line_dash="dash",
                   annotation_text=f"Current: {getattr(weather, sweep_var):.1f}")
    fig2.add_hline(y=base, line_color="gray", line_dash="longdash", annotation_text="Hist. avg")
    fig2.update_layout(height=380, plot_bgcolor="white",
                       xaxis_title=sweep_var.replace("_", " ").title(), yaxis_title="Yield",
                       legend=dict(orientation="h", yanchor="bottom", y=1.02))
    st.plotly_chart(fig2, use_container_width=True)
