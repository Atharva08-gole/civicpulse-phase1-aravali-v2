
"""CivicPulse Phase 1 dashboard."""

import sys
from pathlib import Path

import duckdb
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import DUCKDB_PATH
from src.measures import (
    request_volume,
    median_time_to_close,
    p90_time_to_close,
    open_backlog,
)

PAGE_TITLE = "CivicPulse Phase 1 - Service & SLA Analytics"

st.set_page_config(page_title=PAGE_TITLE, layout="wide")
st.title(PAGE_TITLE)
st.caption("Service request volume, closure performance and backlog.")

if not DUCKDB_PATH.exists():
    st.info("Run python -m src.pipeline to populate the warehouse.")
else:
    with duckdb.connect(str(DUCKDB_PATH), read_only=True) as con:
        fact_df = con.execute("SELECT * FROM fact_requests").fetchdf()
        rejected_df = con.execute(
            "SELECT * FROM rejected_requests"
        ).fetchdf()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Request Volume", request_volume(fact_df))
    col2.metric(
        "Median Closure Time",
        f"{median_time_to_close(fact_df):.2f} hours",
    )
    col3.metric(
        "P90 Closure Time",
        f"{p90_time_to_close(fact_df):.2f} hours",
    )
    col4.metric("Open Backlog", open_backlog(fact_df))

    st.subheader("SLA Compliance")
    st.info(
        "Closed-within-allowed-time percentage is not displayed because "
        "approved site/priority SLA targets and working-hours rules "
        "are not yet available."
    )

    st.subheader("Fact Requests")
    st.dataframe(fact_df, use_container_width=True)

    st.subheader("Rejected Requests")
    st.dataframe(rejected_df, use_container_width=True)
