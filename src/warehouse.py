
"""DuckDB warehouse persistence for CivicPulse Phase 1."""

from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4

import duckdb
import pandas as pd

from src.config import DUCKDB_PATH


def write_to_warehouse(
    clean_df: pd.DataFrame,
    rejected_df: pd.DataFrame,
    db_path: Path = DUCKDB_PATH,
    file_name: str = "unknown.csv",
    rows_read: int | None = None,
) -> None:
    """Save valid, rejected and run log records."""

    db_path.parent.mkdir(parents=True, exist_ok=True)

    rows_loaded = len(clean_df)
    rows_set_aside = len(rejected_df)

    if rows_read is None:
        rows_read = rows_loaded + rows_set_aside

    if rows_read != rows_loaded + rows_set_aside:
        raise ValueError("Row counts do not match.")

    with duckdb.connect(str(db_path)) as con:

        # Save valid records
        con.register("_clean_df", clean_df)
        con.execute("""
            CREATE OR REPLACE TABLE stg_requests
            AS SELECT * FROM _clean_df
        """)

        # Save rejected records
        con.register("_rejected_df", rejected_df)
        con.execute("""
            CREATE OR REPLACE TABLE rejected_requests
            AS SELECT * FROM _rejected_df
        """)

        # Create run log table
        con.execute("""
            CREATE TABLE IF NOT EXISTS run_log (
                run_id VARCHAR,
                file_name VARCHAR,
                run_timestamp TIMESTAMP,
                rows_read INTEGER,
                rows_loaded INTEGER,
                rows_set_aside INTEGER,
                status VARCHAR
            )
        """)

        # Save execution details
        con.execute("""
            INSERT INTO run_log VALUES (?, ?, ?, ?, ?, ?, ?)
        """, [
            str(uuid4()),
            file_name,
            datetime.now(timezone.utc).replace(tzinfo=None),
            rows_read,
            rows_loaded,
            rows_set_aside,
            "SUCCESS"
        ])

    print("Run log entry saved successfully.")
