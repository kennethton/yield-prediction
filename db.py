"""
db.py — Databricks Serverless SQL Warehouse connection
Credentials via .streamlit/secrets.toml or environment variables.
"""

import os
import pandas as pd
import streamlit as st
from databricks import sql


def _cfg(key: str) -> str:
    try:
        return st.secrets["databricks"][key]
    except (KeyError, FileNotFoundError):
        env_map = {
            "server_hostname": "DATABRICKS_HOST",
            "http_path":       "DATABRICKS_HTTP_PATH",
            "access_token":    "DATABRICKS_TOKEN",
        }
        val = os.environ.get(env_map.get(key, key))
        if not val:
            raise EnvironmentError(f"Missing Databricks config key: '{key}'")
        return val


@st.cache_resource(show_spinner="Connecting to Databricks…")
def get_connection():
    return sql.connect(
        server_hostname=_cfg("server_hostname"),
        http_path=_cfg("http_path"),
        access_token=_cfg("access_token"),
    )


def query(sql_text: str) -> pd.DataFrame:
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(sql_text)
        rows = cur.fetchall()
        cols = [desc[0] for desc in cur.description]
    return pd.DataFrame(rows, columns=cols)
