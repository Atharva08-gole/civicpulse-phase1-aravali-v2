
"""Data loading utilities for CivicPulse Phase 1."""

from pathlib import Path
import pandas as pd

from src.config import RAW_DATA_DIR


def load_raw_requests(
    file_path: Path = RAW_DATA_DIR / "AEFS_requests_2025_11.csv"
) -> pd.DataFrame:
    """Load one selected monthly CSV file."""

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Monthly data file not found: {file_path}"
        )

    df = pd.read_csv(file_path, sep="\t")

    df = df.rename(columns={
        "REQ_NO": "request_id",
        "SITE": "site_id",
        "PRIORITY": "priority",
        "STATUS": "status"
})

    if df.empty:
        raise ValueError("The selected monthly CSV file is empty.")

    print(f"File loaded: {file_path.name}")
    print(f"Rows read: {len(df)}")

    return df
