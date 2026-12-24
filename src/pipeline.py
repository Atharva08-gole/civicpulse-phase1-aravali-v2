
"""Pipeline entrypoint for CivicPulse Phase 1."""

from src.checks import validate_requests
from src.config import DUCKDB_PATH, RAW_DATA_DIR
from src.loader import load_raw_requests
from src.warehouse import write_to_warehouse


def run_pipeline() -> None:
    """Load, validate and save all monthly CSV files."""

    monthly_files = sorted(RAW_DATA_DIR.glob("*.csv"))

    if not monthly_files:
        raise FileNotFoundError(
            f"No monthly CSV files found in {RAW_DATA_DIR}"
        )

    total_read = 0
    total_loaded = 0
    total_rejected = 0

    print(f"\nFound {len(monthly_files)} monthly files.")

    for file_path in monthly_files:

        print(f"\n--- Processing {file_path.name} ---")

        # Step 1: Read one monthly file
        raw_df = load_raw_requests(file_path)

        # Step 2: Validate records
        clean_df, rejected_df = validate_requests(raw_df)

        # Step 3: Check row counts
        rows_read = len(raw_df)
        rows_loaded = len(clean_df)
        rows_set_aside = len(rejected_df)

        assert rows_read == rows_loaded + rows_set_aside, (
            f"Row count mismatch in {file_path.name}"
        )

        # Step 4: Save monthly records and run log
        write_to_warehouse(
            clean_df,
            rejected_df,
            db_path=DUCKDB_PATH,
            file_name=file_path.name,
            rows_read=rows_read,
        )

        total_read += rows_read
        total_loaded += rows_loaded
        total_rejected += rows_set_aside

        print(f"Rows read: {rows_read}")
        print(f"Rows loaded: {rows_loaded}")
        print(f"Rows set aside: {rows_set_aside}")
        print("Status: SUCCESS")

    # Step 5: Display combined results
    print("\n========== FINAL PIPELINE SUMMARY ==========")
    print(f"Monthly files processed: {len(monthly_files)}")
    print(f"Total rows read: {total_read}")
    print(f"Total rows loaded: {total_loaded}")
    print(f"Total rows set aside: {total_rejected}")
    print("Status: SUCCESS")
    print("All monthly files processed successfully.")


if __name__ == "__main__":
    run_pipeline()
