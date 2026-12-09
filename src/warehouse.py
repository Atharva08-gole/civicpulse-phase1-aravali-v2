"""DuckDB warehouse persistence for CivicPulse Phase 1."""

from pathlib import Path
import duckdb
import pandas as pd

from src.config import DUCKDB_PATH


def write_to_warehouse(
    clean_df: pd.DataFrame,
    rejected_df: pd.DataFrame,
    db_path: Path = DUCKDB_PATH,
) -> None:
    """Persist clean_df and rejected_df to stg_requests and rejected_requests tables."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(db_path)) as con:
        con.register("_clean_df", clean_df)
        con.execute("CREATE OR REPLACE TABLE stg_requests AS SELECT * FROM _clean_df")
        con.register("_rejected_df", rejected_df)
        con.execute("CREATE OR REPLACE TABLE rejected_requests AS SELECT * FROM _rejected_df")
