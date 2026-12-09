# CivicPulse Phase 1

Service & SLA analytics data pipeline and starter dashboard backed by Pandera validation and DuckDB.

## Project Structure

```text
├── app/
│   └── dashboard.py       # Streamlit analytics dashboard
├── data/
│   ├── raw/               # Raw input CSV files
│   └── warehouse/         # Local DuckDB warehouse (civicpulse.duckdb)
├── src/
│   ├── __init__.py
│   ├── config.py          # Workspace paths and DuckDB location
│   ├── loader.py          # CSV ingestion (with sample fallback)
│   ├── checks.py          # Pandera DataFrameSchema validation
│   ├── warehouse.py       # DuckDB table persistence
│   └── pipeline.py        # Pipeline orchestrator (`python -m src.pipeline`)
├── .gitignore
├── Dockerfile
└── requirements.txt
```

## Quick Start

### 1. Local Setup

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Run the Pipeline

Place raw `.csv` files in `data/raw/` (or run directly to use the built-in sample dataset):

```bash
python -m src.pipeline
```

This validates records (`request_id`, `site_id`, `priority`, `status`) with Pandera and writes `stg_requests` and `rejected_requests` to `data/warehouse/civicpulse.duckdb`.

### 3. Launch the Dashboard

```bash
streamlit run app/dashboard.py
```

### 4. Run with Docker

```bash
docker build -t civicpulse-phase1 .
docker run --rm civicpulse-phase1
```
