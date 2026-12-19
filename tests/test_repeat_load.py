
"""Test that loading the same month twice creates no duplicate rows."""

import tempfile
import unittest
from pathlib import Path

import duckdb

from src.loader import load_raw_requests
from src.checks import validate_requests
from src.warehouse import write_to_warehouse
from src.config import RAW_DATA_DIR


class TestRepeatLoad(unittest.TestCase):

    def test_same_month_twice(self):
        file_path = RAW_DATA_DIR / "AEFS_requests_2025_11.csv"

        # Check that the November file exists
        self.assertTrue(file_path.exists(), "November file not found")

        # Use a temporary database for testing
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "test_civicpulse.duckdb"

            row_counts = []

            # Load the same month twice
            for run_number in range(1, 3):

                raw_df = load_raw_requests(file_path)
                clean_df, rejected_df = validate_requests(raw_df)

                write_to_warehouse(
                    clean_df,
                    rejected_df,
                    db_path=db_path,
                    file_name=file_path.name,
                    rows_read=len(raw_df),
                )

                # Read saved row counts from DuckDB
                with duckdb.connect(str(db_path), read_only=True) as con:
                    clean_count = con.execute(
                        "SELECT COUNT(*) FROM stg_requests"
                    ).fetchone()[0]

                    rejected_count = con.execute(
                        "SELECT COUNT(*) FROM rejected_requests"
                    ).fetchone()[0]

                row_counts.append((clean_count, rejected_count))

                print(
                    f"Load {run_number}: "
                    f"Loaded={clean_count}, Rejected={rejected_count}"
                )

            # Both loads must have identical row counts
            self.assertEqual(row_counts[0], row_counts[1])

            print("\nSUCCESS: Repeat-load test passed!")
            print("Both loads have identical row counts.")


if __name__ == "__main__":
    unittest.main(verbosity=2)
