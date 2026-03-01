"""
yield_model.py — Monte-Carlo yield prediction with uncertainty quantification.
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from dataclasses import dataclass


@dataclass
class YieldPrediction:
    crop: str
    base_yield: float
    predicted_yield: float
    p10: float
    p25: float
    p75: float
    p90: float
    unit: str
    risk_level: str
    warnings: list
    scenario_table: pd.DataFrame


@dataclass
class WeatherFeatures:
    avg_temp_c: float
    gdd_accumulated: float
    rainfall_mm: float
    rainfall_deficit_mm: float
    heat_stress_days: int
    frost_risk_days: int
    drought_index: float
    solar_radiation_mj: float


CROP_PARAMS = {
    "corn": dict(base_yield=180, unit="bu/ac", optimal_gdd=2700, heat_threshold_c=35,
                 rain_optimal_mm=500, rain_critical_mm=200,
                 gdd_weight=0.30, rain_weight=0.35, heat_stress_weight=-0.20, drought_weight=-0.15),
    "wheat": dict(base_yield=50, unit="bu/ac", optimal_gdd=1800, heat_threshold_c=30,
                  rain_optimal_mm=400, rain_critical_mm=150,
                  gdd_weight=0.25, rain_weight=0.40, heat_stress_weight=-0.20, drought_weight=-0.15),
    "soybean": dict(base_yield=52, unit="bu/ac", optimal_gdd=2400, heat_threshold_c=34,
                    rain_optimal_mm=450, rain_critical_mm=180,
                    gdd_weight=0.25, rain_weight=0.35, heat_stress_weight=-0.25, drought_weight=-0.15),
    "cotton": dict(base_yield=900, unit="lb/ac", optimal_gdd=2200, heat_threshold_c=38,
                   rain_optimal_mm=700, rain_critical_mm=300,
                   gdd_weight=0.30, rain_weight=0.30, heat_stress_weight=-0.20, drought_weight=-0.20),
}


def _score(value, optimal, critical):
    if value >= optimal: return 1.0
    if value <= critical: return 0.0
    return (value - critical) / (optimal - critical)


def predict_yield(crop: str, weather: WeatherFeatures, n_simulations: int = 5000, seed: int = 42) -> YieldPrediction:
    rng = np.random.default_rng(seed)
    p = CROP_PARAMS.get(crop, CROP_PARAMS["corn"])
    base = p["base_yield"]

    gdd_score  = _score(weather.gdd_accumulated, p["optimal_gdd"], 0.4 * p["optimal_gdd"])
    rain_score = _score(weather.rainfall_mm, p["rain_optimal_mm"], p["rain_critical_mm"])
    heat_pen   = min(1.0, weather.heat_stress_days / 15)
    drought_pen = weather.drought_index

    det_factor = max(0.1, (
        1.0
        + p["gdd_weight"]          * (gdd_score - 0.5)
        + p["rain_weight"]         * (rain_score - 0.5)
        + p["heat_stress_weight"]  * heat_pen
        + p["drought_weight"]      * drought_pen
    ))
    point = base * det_factor

    combined_sigma = np.sqrt(0.06**2 + 0.05**2 + 0.08**2)
    sim = np.clip(point * (1 + rng.normal(0, combined_sigma, n_simulations)), 0, base * 2.5)
    p10, p25, p75, p90 = np.percentile(sim, [10, 25, 75, 90])

    pct = (point - base) / base * 100
    risk = "Low" if pct >= -5 else "Moderate" if pct >= -15 else "High" if pct >= -25 else "Critical"

    warnings = []
    if rain_score < 0.5:
        drop = abs(p["rain_weight"] * (rain_score - 0.5)) * 100
        warnings.append(f"⚠️ Rainfall deficit of {weather.rainfall_deficit_mm:.0f} mm — yield could drop {drop*0.8:.0f}–{drop*1.3:.0f}% if rainfall stays below {p['rain_critical_mm']} mm.")
    if heat_pen > 0.3:
        warnings.append(f"🌡️ {weather.heat_stress_days} heat-stress day(s) detected (>{p['heat_threshold_c']}°C). Pollination and grain fill at risk.")
    if weather.frost_risk_days > 0:
        warnings.append(f"❄️ {weather.frost_risk_days} frost-risk day(s) in 14-day forecast.")
    if drought_pen > 0.5:
        warnings.append(f"🏜️ Drought index at {drought_pen:.2f} — irrigation strongly recommended.")

    scenarios = pd.DataFrame({
        "Scenario": ["Optimistic (P90)", "Base case", "Moderate stress (P25)", "Severe stress (P10)"],
        f"Yield ({p['unit']})": [f"{p90:.1f}", f"{point:.1f}", f"{p25:.1f}", f"{p10:.1f}"],
        "vs. Average": [f"+{(p90-base)/base*100:.1f}%", f"{(point-base)/base*100:+.1f}%",
                        f"{(p25-base)/base*100:+.1f}%", f"{(p10-base)/base*100:+.1f}%"],
    })

    return YieldPrediction(crop=crop, base_yield=base, predicted_yield=point,
                           p10=p10, p25=p25, p75=p75, p90=p90,
                           unit=p["unit"], risk_level=risk, warnings=warnings, scenario_table=scenarios)


def sensitivity_analysis(crop: str, weather: WeatherFeatures, variable: str = "rainfall_mm", n_points: int = 20) -> pd.DataFrame:
    p = CROP_PARAMS.get(crop, CROP_PARAMS["corn"])
    if variable == "rainfall_mm":
        values = np.linspace(p["rain_critical_mm"] * 0.5, p["rain_optimal_mm"] * 1.2, n_points)
    elif variable == "heat_stress_days":
        values = np.linspace(0, 20, n_points)
    else:
        values = np.linspace(0, 1, n_points)

    records = []
    for v in values:
        w = WeatherFeatures(**{**weather.__dict__, variable: v})
        pred = predict_yield(crop, w)
        records.append({variable: v, "p10": pred.p10, "p25": pred.p25,
                        "median": pred.predicted_yield, "p75": pred.p75, "p90": pred.p90})
    return pd.DataFrame(records)
