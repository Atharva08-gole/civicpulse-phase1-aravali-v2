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
    """Save monthly valid, rejected and run-log records."""

    db_path.parent.mkdir(parents=True, exist_ok=True)

    rows_loaded = len(clean_df)
    rows_set_aside = len(rejected_df)

    if rows_read is None:
        rows_read = rows_loaded + rows_set_aside

    if rows_read != rows_loaded + rows_set_aside:
        raise ValueError("Row counts do not match.")

    # Work on copies to avoid modifying the original DataFrames.
    clean_df = clean_df.copy()
    rejected_df = rejected_df.copy()

    clean_df["source_file"] = file_name
    rejected_df["source_file"] = file_name

    with duckdb.connect(str(db_path)) as con:

        tables = [
            ("stg_requests", clean_df, "_clean_df"),
            ("rejected_requests", rejected_df, "_rejected_df"),
        ]

        for table_name, dataframe, registration in tables:

            con.register(registration, dataframe)

            # Create the table if it does not exist.
            con.execute(f"""
                CREATE TABLE IF NOT EXISTS {table_name}
                AS SELECT * FROM {registration}
                WHERE FALSE
            """)

            # Read existing table columns.
            columns = [
                row[1]
                for row in con.execute(
                    f"PRAGMA table_info('{table_name}')"
                ).fetchall()
            ]

            # Handle older tables without source_file.
            if "source_file" not in columns:
                con.execute(f"DELETE FROM {table_name}")
                con.execute(
                    f"ALTER TABLE {table_name} "
                    "ADD COLUMN source_file VARCHAR"
                )
                columns.append("source_file")

            # Check that all incoming columns exist in the table.
            missing_columns = [
                column
                for column in dataframe.columns
                if column not in columns
            ]

            if missing_columns:
                raise ValueError(
                    f"Missing columns in {table_name}: {missing_columns}"
                )

            # Remove only the previous records for this month.
            con.execute(
                f"DELETE FROM {table_name} WHERE source_file = ?",
                [file_name],
            )

            # Insert records by matching column names.
            column_list = ", ".join(
                f'"{column}"' for column in dataframe.columns
            )

            con.execute(f"""
                INSERT INTO {table_name} ({column_list})
                SELECT {column_list}
                FROM {registration}
            """)

            con.unregister(registration)

        # Create the run log table.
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

        # Record this monthly execution.
        con.execute("""
            INSERT INTO run_log VALUES (?, ?, ?, ?, ?, ?, ?)
        """, [
            str(uuid4()),
            file_name,
            datetime.now(timezone.utc).replace(tzinfo=None),
            rows_read,
            rows_loaded,
            rows_set_aside,
            "SUCCESS",
        ])

    print(f"Saved monthly records: {file_name}")
    print(f"Rows loaded: {rows_loaded}")
    print(f"Rows set aside: {rows_set_aside}")
    print("Run log entry saved successfully.")