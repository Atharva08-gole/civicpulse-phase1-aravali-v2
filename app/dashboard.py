"""Starter Streamlit dashboard for CivicPulse Phase 1."""

import sys
from pathlib import Path

import duckdb
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import DUCKDB_PATH

PAGE_TITLE = "CivicPulse Phase 1 — Service & SLA Analytics"

st.set_page_config(page_title=PAGE_TITLE, layout="wide")
st.title(PAGE_TITLE)
st.caption("Service request ingestion, data quality monitoring, and SLA analytics.")

if not DUCKDB_PATH.exists():
    st.info(
        "Warehouse database not found yet. Run `python -m src.pipeline` to populate "
        f"`{DUCKDB_PATH}`."
    )
else:
    with duckdb.connect(str(DUCKDB_PATH), read_only=True) as con:
        stg_df = con.execute("SELECT * FROM stg_requests").fetchdf()
        rejected_df = con.execute("SELECT * FROM rejected_requests").fetchdf()

    col1, col2 = st.columns(2)
    col1.metric("Clean Requests (stg_requests)", len(stg_df))
    col2.metric("Rejected Requests (rejected_requests)", len(rejected_df))

    st.subheader("Staging Requests")
    st.dataframe(stg_df, use_container_width=True)

    if not rejected_df.empty:
        st.subheader("Rejected Requests")
        st.dataframe(rejected_df, use_container_width=True)
