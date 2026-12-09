"""Configuration paths for CivicPulse Phase 1."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = BASE_DIR / "data" / "raw"
WAREHOUSE_DIR = BASE_DIR / "data" / "warehouse"
DUCKDB_PATH = WAREHOUSE_DIR / "civicpulse.duckdb"
