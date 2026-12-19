
"""Pipeline entrypoint for CivicPulse Phase 1."""

from src.checks import validate_requests
from src.config import DUCKDB_PATH, RAW_DATA_DIR
from src.loader import load_raw_requests
from src.warehouse import write_to_warehouse


def run_pipeline() -> None:
    """Load, validate and save one monthly file."""

    file_path = RAW_DATA_DIR / "AEFS_requests_2025_11.csv"

    # Step 1: Read the monthly file
    raw_df = load_raw_requests(file_path)

    # Step 2: Validate records
    clean_df, rejected_df = validate_requests(raw_df)

    # Step 3: Check row counts
    rows_read = len(raw_df)
    rows_loaded = len(clean_df)
    rows_set_aside = len(rejected_df)

    assert rows_read == rows_loaded + rows_set_aside, (
        "Row count mismatch!"
    )

    # Step 4: Save data and run log
    write_to_warehouse(
        clean_df,
        rejected_df,
        db_path=DUCKDB_PATH,
        file_name=file_path.name,
        rows_read=rows_read,
    )

    # Step 5: Display results
    print("\n--- Pipeline Results ---")
    print(f"File: {file_path.name}")
    print(f"Rows read: {rows_read}")
    print(f"Rows loaded: {rows_loaded}")
    print(f"Rows set aside: {rows_set_aside}")
    print("Status: SUCCESS")
    print("Pipeline completed successfully.")


if __name__ == "__main__":
    run_pipeline()
