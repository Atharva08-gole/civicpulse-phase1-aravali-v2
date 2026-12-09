"""Data loading utilities for CivicPulse Phase 1."""

from pathlib import Path
import pandas as pd

from src.config import RAW_DATA_DIR


def load_raw_requests(raw_dir: Path = RAW_DATA_DIR) -> pd.DataFrame:
    """Load CSV files from raw_dir, or return a sample DataFrame if none are present."""
    csv_files = sorted(raw_dir.glob("*.csv")) if raw_dir.exists() else []
    if not csv_files:
        return pd.DataFrame(
            [
                {"request_id": "REQ-001", "site_id": "SITE-A", "priority": "High", "status": "Open"},
                {"request_id": "REQ-002", "site_id": "SITE-B", "priority": "Medium", "status": "In Progress"},
                {"request_id": "REQ-003", "site_id": "SITE-A", "priority": "Low", "status": "Closed"},
            ]
        )

    frames = [pd.read_csv(path) for path in csv_files]
    return pd.concat(frames, ignore_index=True)
