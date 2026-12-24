
"""Data loading utilities for CivicPulse Phase 1."""

from pathlib import Path
import pandas as pd

from src.config import RAW_DATA_DIR


def load_raw_requests(file_path: Path | None = None) -> pd.DataFrame:
    """Load one monthly file or combine all monthly CSV files."""

    if file_path is not None:
        files = [Path(file_path)]
    else:
        files = sorted(RAW_DATA_DIR.glob("*.csv"))

    if not files:
        raise FileNotFoundError(
            f"No monthly CSV files found in {RAW_DATA_DIR}"
        )

    frames = []

    for path in files:
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        df = pd.read_csv(path, sep="\t")

        if df.empty:
            print(f"Skipping empty file: {path.name}")
            continue

        df = df.rename(columns={
            "REQ_NO": "request_id",
            "SITE": "site_id",
            "PRIORITY": "priority",
            "STATUS": "status"
        })

        df["source_file"] = path.name
        frames.append(df)

        print(f"Loaded: {path.name} | Rows: {len(df)}")

    if not frames:
        raise ValueError("All monthly CSV files are empty.")

    combined_df = pd.concat(frames, ignore_index=True, sort=False)

    print("\n--- Combined Loading Results ---")
    print(f"Files processed: {len(frames)}")
    print(f"Total rows read: {len(combined_df)}")

    return combined_df
