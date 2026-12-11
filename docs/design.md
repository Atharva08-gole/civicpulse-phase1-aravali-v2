# CivicPulse Phase 1 — DuckDB and Data Quality Design

## 1. Purpose and source of truth

This document records the current implementation design for the CivicPulse service analytics warehouse. Business requirements are based on the AEFS Service Analytics Platform BRD v1.0. Implementation details are based on the repository source code. Items marked **Pending** are not approved client rules.

## 2. Data flow

1. Monthly CSV files are placed locally in `data/raw/`; raw files are never edited.
2. `src/loader.py` reads each CSV as strings to preserve identifiers and source values.
3. `src/checks.py` maps AEFS source columns, normalizes values and classifies accepted, rejected and out-of-scope records.
4. `src/warehouse.py` rebuilds DuckDB staging, dimensions, fact and daily aggregate tables.
5. `app/dashboard.py` reads privacy-safe warehouse tables.

Database file: `data/warehouse/civicpulse.duckdb`.

## 3. Source-to-canonical mapping

| AEFS source column | Canonical warehouse field | Treatment |
|---|---|---|
| `REQ_NO` | `request_id` | String identifier |
| `RAISED_ON` | `raised_at` | Parsed timestamp; required |
| `COMPLETED_ON` | `completed_at` | Parsed timestamp; nullable for open requests |
| `CATEGORY` | `category` | Trimmed, uppercase |
| `SITE` | `site_id` | Trimmed, uppercase; blank becomes `UNALLOCATED` |
| `STATUS` | `status` | Trimmed, uppercase |
| `SOURCE` | `source_channel` | Trimmed, uppercase |
| `FLAT` | `flat_reference` | Retained for traceability |
| `PRIORITY` | `priority_reported` | Preserved as supplied; not used as derived priority |
| `RESIDENT`, `MOBILE` | Not stored | Personal data excluded from DuckDB |

## Tables

- **Raw table:** `raw_requests` — privacy-safe source records retained for traceability.
- **Rejects table:** `rejected_requests` — records set aside for data-quality or deduplication reasons.
- **Run log table:** `run_log` — file-level pipeline execution history and row counts.
- **Fact table:** `fact_requests` — accepted service requests for analysis.
- **Dimension tables:** `dim_site`, `dim_category`, and `dim_calendar` — descriptive site, category, and date information.
- **Daily table:** `daily_site_category` — daily requests raised, requests closed, and end-of-day open requests by site and category.

The warehouse also contains the supporting staging table `stg_requests`, the `excluded_requests` audit table, the `site_sla_targets` table, and the `v_dashboard_summary` view.

## 4. DuckDB tables and columns

### 4.1 `raw_requests`

Source-shaped records retained for traceability in DuckDB, with personal fields `RESIDENT` and `MOBILE` removed before persistence. The table contains `source_file`, `source_row_number`, and the remaining original source columns (for example `REQ_NO`, `RAISED_ON`, `COMPLETED_ON`, `CATEGORY`, `SITE`, `STATUS`, `SOURCE`, `FLAT`, and `PRIORITY`). Source values are preserved as strings. The exact source-column list follows the supplied CSV headers.

### 4.2 `stg_requests`

Accepted, in-scope service request records after normalization and basic validation.

| Column | Type / meaning |
|---|---|
| `request_id` | VARCHAR; AEFS request reference |
| `raised_at` | TIMESTAMP; request opened time |
| `completed_at` | TIMESTAMP, nullable; completion time |
| `category` | VARCHAR; normalized category |
| `site_id` | VARCHAR; normalized site or `UNALLOCATED` |
| `status` | VARCHAR; normalized status |
| `source_channel` | VARCHAR; source channel |
| `flat_reference` | VARCHAR; flat/tower reference for traceability |
| `priority_reported` | VARCHAR; priority as entered in source |
| `source_file` | VARCHAR; source filename |
| `source_row_number` | BIGINT; row position within source file |
| `reason_code`, `reason_detail` | VARCHAR; empty for accepted records |
| `is_in_scope` | BOOLEAN; true for service requests in this table |
| `request_date`, `completion_date` | DATE; date portions of timestamps |
| `completion_hours` | DOUBLE; elapsed wall-clock hours, not contractual SLA time |
| `priority` | VARCHAR, currently NULL pending approved category-priority mapping |
| `priority_mapping_status` | VARCHAR; pending mapping indicator |

### 4.3 `rejected_requests`

Rows set aside for data-quality or deduplication reasons. Columns follow the normalized staging structure, with `reason_code` and `reason_detail` populated.

### 4.4 `excluded_requests`

Records identified as not part of service-request measures but retained for audit/accounting.

| Reason code | Meaning |
|---|---|
| `EXCLUDED_TEST_RECORD` | Category is marked TEST; BRD says TEST rows are not requests. |
| `EXCLUDED_NON_SERVICE_CATEGORY` | Amenity booking or visitor pass; excluded from every service measure. |

### 4.5 `run_log`

| Column | Type | Meaning |
|---|---|---|
| `run_id` | VARCHAR | Identifier for one pipeline execution |
| `source_file` | VARCHAR | Monthly source filename |
| `rows_read` | BIGINT | Rows read from the source file |
| `rows_loaded` | BIGINT | Accepted in-scope service requests |
| `rows_set_aside` | BIGINT | Rejected plus excluded records |
| `started_at`, `completed_at` | TIMESTAMP | Processing timestamps |
| `duration_seconds` | DOUBLE | File processing duration |
| `run_status` | VARCHAR | File processing status |
| `notes` | VARCHAR | Non-sensitive processing note |

Row accounting is checked before warehouse persistence: `rows_read = rows_loaded + rows_set_aside` for the current input set.

### 4.6 `dim_site`

| Column | Type | Meaning |
|---|---|---|
| `site_key` | BIGINT | Generated warehouse key |
| `site_id` | VARCHAR | Site name; includes `UNALLOCATED` where needed |

### 4.7 `dim_category`

| Column | Type | Meaning |
|---|---|---|
| `category_key` | BIGINT | Generated warehouse key |
| `category` | VARCHAR | Normalized category label |

### 4.8 `dim_calendar`

| Column | Type | Meaning |
|---|---|---|
| `calendar_date` | DATE | Calendar date |
| `calendar_year` | INTEGER | Year |
| `calendar_month` | INTEGER | Month number |
| `month_name` | VARCHAR | Month name |
| `day_of_month` | INTEGER | Day number |
| `day_of_week` | INTEGER | Day of week |

### 4.9 `site_sla_targets`

The target table is created with the following intended canonical fields. It remains empty until the actual client targets file is inspected and mapped.

| Column | Type | Meaning |
|---|---|---|
| `site_id` | VARCHAR | Site |
| `priority` | VARCHAR | Approved priority |
| `target_hours` | DOUBLE | Contractual allowed time |
| `working_hours_only` | BOOLEAN | Whether the contract clock uses working hours only |
| `penalty_rate` | DOUBLE | Contract penalty rate |
| `monthly_penalty_cap` | DOUBLE | Monthly cap |
| `source_file` | VARCHAR | Targets source filename |
| `target_status` | VARCHAR | Defaults to `PENDING_TARGETS_FILE` |

These are proposed canonical warehouse fields, not verified source-workbook headers. They must be mapped after reviewing the actual targets file.

### 4.10 `fact_requests`

One accepted service request per canonical request ID, joined to site and category dimensions.

| Column | Type | Meaning |
|---|---|---|
| `request_id` | VARCHAR | Request identifier |
| `raised_at`, `completed_at` | TIMESTAMP | Open and completion timestamps |
| `request_date`, `completion_date` | DATE | Date fields |
| `site_key`, `category_key` | BIGINT | Dimension keys |
| `site_id`, `category` | VARCHAR | Business labels |
| `status`, `source_channel` | VARCHAR | Request attributes |
| `flat_reference` | VARCHAR | Traceability field |
| `priority_reported` | VARCHAR | Source-entered priority |
| `priority` | VARCHAR, nullable | Awaiting approved category mapping |
| `priority_mapping_status` | VARCHAR | Mapping status |
| `completion_hours` | DOUBLE | Elapsed wall-clock completion hours |
| `target_hours` | DOUBLE, nullable | Awaiting site targets |
| `completed_within_sla` | BOOLEAN, nullable | Awaiting approved SLA rules |
| `is_sla_breach` | BOOLEAN, nullable | Awaiting approved SLA rules |
| `penalty_exposure` | DOUBLE, nullable | Awaiting approved penalty rates/caps |
| `source_file` | VARCHAR | Source filename |

### 4.11 `daily_site_category`

| Column | Type | Meaning |
|---|---|---|
| `calendar_date` | DATE | Snapshot date |
| `site_id` | VARCHAR | Site |
| `category` | VARCHAR | Category |
| `requests_raised` | BIGINT | Requests raised on the date |
| `requests_closed` | BIGINT | Requests completed on the date |
| `open_requests_end_of_day` | BIGINT | Requests raised on/before date and not completed by end of date |

### 4.12 `v_dashboard_summary`

Dashboard view containing `total_requests`, `completed_requests`, `open_requests`, and `unallocated_requests`.

## 5. Row-check reason codes

| Reason code | One-line meaning |
|---|---|
| `MISSING_REQUEST_ID` | `REQ_NO` is blank, so the row cannot be identified as a request. |
| `INVALID_RAISED_DATETIME` | `RAISED_ON` is blank or cannot be parsed using supported source date formats. |
| `COMPLETION_BEFORE_RAISED` | `COMPLETED_ON` is earlier than `RAISED_ON`; the record is set aside for review. |
| `DUPLICATE_REQUEST_CHANNEL` | A repeated `REQ_NO` is set aside because app/phone copies represent one request under the BRD. |
| `EXCLUDED_TEST_RECORD` | TEST records are not service requests and are excluded from measures. |
| `EXCLUDED_NON_SERVICE_CATEGORY` | Amenity bookings and visitor passes are excluded from every service measure. |

A blank site is retained as `UNALLOCATED`, not rejected. Blank completion time is valid for requests that remain open.

## 6. Current input inventory and reconciliation

The current uploaded workspace contains November 2025 through June 2026 (eight monthly CSVs), totalling 19,116 source rows. The current code-level classification produced:

| Classification | Rows |
|---|---:|
| Accepted service requests | 15,279 |
| Rejected / duplicate rows | 812 |
| Excluded non-service rows | 3,025 |
| **Total accounted for** | **19,116** |

This is a partial development dataset. The BRD states twelve monthly files and 31,722 rows for November 2025–October 2026. Four monthly files and the site targets file are not present in the current uploaded workspace. Re-run the counts after all client files are supplied.

## 7. Business rules and implementation status

| BRD rule / requirement | Status |
|---|---|
| Raw files are never edited | Implemented; loader reads source files only |
| Raw files stay out of Git; resident PII stays out of DuckDB | `.gitignore` excludes local data; resident/mobile fields are not mapped |
| Missing site reported as `UNALLOCATED` | Implemented |
| TEST rows excluded | Implemented |
| Amenity booking and visitor pass excluded from every measure | Implemented |
| Duplicate request numbers counted once | Implemented by canonical deduplication; duplicate copy set aside |
| Per-file run log and row reconciliation | Implemented |
| Request, site, category and calendar structures | Implemented |
| Daily opened, closed and end-of-day open table | Implemented |
| Category determines priority | Pending client-approved category-to-priority list |
| Site/priority SLA targets | Pending actual targets file and contract rules |
| Working-hours calculations | Pending target file and client clarification |
| Penalty exposure and monthly cap | Pending target file and approved calculation rules |
| Time on hold | Not calculable from current status-only source; BRD open point |
| Emergency response time | Not calculable because response timestamp is not present; BRD open point |

## 8. Privacy and dashboard design

Resident names and mobile numbers are not stored in DuckDB. The general dashboard query does not display flat references. Flat references are retained in the fact table for request-level breach traceability and must only be exposed in an appropriately restricted report if required. Raw source files remain local and ignored by Git.

## 9. Refresh and idempotency

The pipeline rebuilds analytical data tables from all source CSVs in `data/raw/`, so rerunning the same input set does not append duplicate fact rows. `run_log` retains a file-level history of each execution. Replacing or correcting a monthly source file and rebuilding recalculates the warehouse from the current raw-file set.

## 10. Approval

| Reviewer | Status | Date | Notes |
|---|---|---|---|
| Mentor / Client | Pending | To be completed | Review and approve table design, reason codes, assumptions and open points. |
