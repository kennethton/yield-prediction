"""page_data_explorer.py"""

import streamlit as st
import db

TABLE = "workspace.default.correct_yields_weather"

SAMPLE_QUERIES = {
    "Preview table": f"SELECT * FROM {TABLE} LIMIT 100",
    "Avg yield by commodity & year": f"""
SELECT `Commodity Name` AS crop, `Yield Year` AS year,
       ROUND(AVG(`Yield Amount`), 2) AS avg_yield,
       ROUND(STDDEV(`Yield Amount`), 2) AS std_yield,
       COUNT(*) AS n_records
FROM {TABLE}
WHERE `Yield Amount` IS NOT NULL
GROUP BY `Commodity Name`, `Yield Year`
ORDER BY year DESC, avg_yield DESC""",
    "Yield by state (latest year)": f"""
SELECT `State Name` AS state, `Commodity Name` AS crop,
       ROUND(AVG(`Yield Amount`), 2) AS avg_yield,
       ROUND(AVG(`avg_precipitation`), 2) AS avg_precip,
       ROUND(AVG(`avg_temp_max`), 1) AS avg_temp_max,
       COUNT(*) AS n_counties
FROM {TABLE}
WHERE `Yield Year` = (SELECT MAX(`Yield Year`) FROM {TABLE})
  AND `Yield Amount` IS NOT NULL
GROUP BY `State Name`, `Commodity Name`
ORDER BY avg_yield DESC""",
    "Precipitation vs yield": f"""
SELECT `Commodity Name` AS crop,
       ROUND(AVG(`avg_precipitation`), 2) AS avg_precip,
       ROUND(AVG(`Yield Amount`), 2) AS avg_yield,
       `Yield Year` AS year
FROM {TABLE}
WHERE `Yield Amount` IS NOT NULL AND `avg_precipitation` IS NOT NULL
GROUP BY `Commodity Name`, `Yield Year`
ORDER BY year, crop""",
    "Counties below historical avg": f"""
WITH hist AS (
    SELECT `Commodity Name` AS crop, AVG(`Yield Amount`) AS hist_avg
    FROM {TABLE} WHERE `Yield Amount` IS NOT NULL GROUP BY `Commodity Name`
)
SELECT t.`State Name` AS state, t.`County Name` AS county,
       t.`Commodity Name` AS crop, t.`Yield Year` AS year,
       ROUND(t.`Yield Amount`, 2) AS yield_amount,
       ROUND(h.hist_avg, 2) AS hist_avg,
       ROUND((t.`Yield Amount` - h.hist_avg) / h.hist_avg * 100, 1) AS pct_delta
FROM {TABLE} t JOIN hist h ON t.`Commodity Name` = h.crop
WHERE t.`Yield Amount` < h.hist_avg * 0.85
  AND t.`Yield Year` = (SELECT MAX(`Yield Year`) FROM {TABLE})
ORDER BY pct_delta ASC LIMIT 100""",
}


def render():
    st.title("🔎 Data Explorer")
    st.caption(f"Ad-hoc SQL against `{TABLE}`")

    selected = st.selectbox("Quick queries", ["(custom)"] + list(SAMPLE_QUERIES.keys()))
    default_sql = SAMPLE_QUERIES.get(selected, f"SELECT * FROM {TABLE} LIMIT 50")

    sql_text = st.text_area("SQL", value=default_sql, height=180)

    if st.button("▶ Run", type="primary"):
        with st.spinner("Querying Databricks…"):
            try:
                df = db.query(sql_text)
                st.success(f"✅ {len(df):,} rows returned")
                st.dataframe(df, use_container_width=True)
                st.download_button("⬇ Download CSV", df.to_csv(index=False),
                                   file_name="query_result.csv", mime="text/csv")
            except Exception as e:
                st.error(f"Query failed: {e}")

    with st.expander("📐 Table Schema"):
        st.code(f"""
Table: {TABLE}

Commodity Code          bigint
Commodity Name          string
State Code              double
State Name              string
State Abbreviation      string
County Code             double
County Name             string
Irrigation Practice Code  double
Irrigation Practice Name  string
Yield Year              double
Yield Amount            double
latitude                double
longitude               double
avg_yield               double
avg_precipitation       string
avg_snowfall            string
avg_snow_depth          string
avg_temp_max            string
avg_temp_min            string
        """)
