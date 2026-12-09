"""Pipeline entrypoint for CivicPulse Phase 1."""

from src.checks import validate_requests
from src.config import DUCKDB_PATH
from src.loader import load_raw_requests
from src.warehouse import write_to_warehouse


def run_pipeline() -> None:
    """Load, validate, and persist service request records into DuckDB."""
    raw_df = load_raw_requests()
    clean_df, rejected_df = validate_requests(raw_df)
    write_to_warehouse(clean_df, rejected_df, db_path=DUCKDB_PATH)
    print(
        f"Pipeline completed: {len(clean_df)} clean rows written to stg_requests, "
        f"{len(rejected_df)} rejected rows written to rejected_requests ({DUCKDB_PATH})."
    )


if __name__ == "__main__":
    run_pipeline()
