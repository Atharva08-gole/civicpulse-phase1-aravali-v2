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
- **Staging table:** `stg_requests` — normalized, in-scope records prepared for analytical processing.
- **Rejects table:** `rejected_requests` — records set aside for data-quality or deduplication reasons.
- **Exclusions table:** `excluded_requests` — out-of-scope records retained for audit and row accounting.
- **Run log table:** `run_log` — file-level pipeline execution history and row counts.
- **Fact table:** `fact_requests` — accepted service requests for analysis.
- **Dimension tables:** `dim_site`, `dim_category`, and `dim_calendar` — descriptive site, category, and date information.
- **Targets table:** `site_sla_targets` — intended site/priority SLA targets; pending receipt and review of the client targets file.
- **Daily table:** `daily_site_category` — daily requests raised, requests closed, and end-of-day open requests by site and category.
- **Dashboard view:** `v_dashboard_summary` — summary measures for the dashboard.

The table definitions below describe the proposed logical design. Primary keys and relationships are documented as design keys; they do not imply that database constraints have already been created or tested.

## 4. DuckDB tables and columns

### 4.1 `raw_requests`

**Grain:** one row per source CSV record.

Source-shaped records are retained for traceability in DuckDB. Personal fields `RESIDENT` and `MOBILE` are removed before persistence. Based on the supplied November 2025 CSV header, the proposed columns are:

| Column | Type / meaning |
|---|---|
| `source_file` | VARCHAR; source filename |
| `source_row_number` | BIGINT; row position within the source file |
| `REQ_NO` | VARCHAR; original request reference |
| `RAISED_ON` | VARCHAR; original raised date/time text |
| `COMPLETED_ON` | VARCHAR; original completion date/time text |
| `CATEGORY` | VARCHAR; original category text |
| `SITE` | VARCHAR; original site text |
| `STATUS` | VARCHAR; original status text |
| `SOURCE` | VARCHAR; original source channel text |
| `FLAT` | VARCHAR; original flat/tower reference |
| `PRIORITY` | VARCHAR; original reported priority |

All source values are preserved as strings. If later monthly files contain additional non-personal source columns, document and approve those columns before adding them to this table. Do not persist `RESIDENT` or `MOBILE`.

### 4.2 `stg_requests`

**Grain:** one normalized, in-scope service-request record that passes the documented row checks and is eligible for the accepted dataset.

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

**Grain:** one source record set aside by a data-quality or deduplication check.

Rows set aside for data-quality or deduplication reasons. The table uses the same normalized record columns as `stg_requests`, including `request_id`, `raised_at`, `completed_at`, `category`, `site_id`, `status`, `source_channel`, `flat_reference`, `priority_reported`, `source_file`, `source_row_number`, `reason_code`, `reason_detail`, `is_in_scope`, `request_date`, `completion_date`, `completion_hours`, `priority`, and `priority_mapping_status`. Values that cannot be parsed or identified may be NULL where appropriate. `reason_code` and `reason_detail` are populated for each rejected row.

### 4.4 `excluded_requests`

**Grain:** one source record classified as out of scope.

Records identified as not part of service-request measures but retained for audit/accounting. For consistent traceability, use the same normalized record columns listed for `rejected_requests`; populate `reason_code` and `reason_detail` with the applicable exclusion reason. Preserve source filename and source row number.

| Reason code | Meaning |
|---|---|
| `EXCLUDED_TEST_RECORD` | Category is marked TEST; BRD says TEST rows are not requests. |
| `EXCLUDED_NON_SERVICE_CATEGORY` | Amenity booking or visitor pass; excluded from every service measure. |

### 4.5 `run_log`

**Grain:** one source-file processing event within one pipeline run. The logical identifier is the combination of `run_id` and `source_file`.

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

**Grain:** one row per distinct normalized site value, including `UNALLOCATED` when present. **Proposed primary key:** `site_key`.

| Column | Type | Meaning |
|---|---|---|
| `site_key` | BIGINT | Generated warehouse key |
| `site_id` | VARCHAR | Site name; includes `UNALLOCATED` where needed |

### 4.7 `dim_category`

**Grain:** one row per distinct normalized category. **Proposed primary key:** `category_key`.

| Column | Type | Meaning |
|---|---|---|
| `category_key` | BIGINT | Generated warehouse key |
| `category` | VARCHAR | Normalized category label |

### 4.8 `dim_calendar`

**Grain:** one row per calendar date. **Proposed primary key:** `calendar_date`.

| Column | Type | Meaning |
|---|---|---|
| `calendar_date` | DATE | Calendar date |
| `calendar_year` | INTEGER | Year |
| `calendar_month` | INTEGER | Month number |
| `month_name` | VARCHAR | Month name |
| `day_of_month` | INTEGER | Day number |
| `day_of_week` | INTEGER | Day of week |

### 4.9 `site_sla_targets`

**Grain:** one row per approved site and priority target combination. **Proposed logical key:** (`site_id`, `priority`); confirm whether effective dates or multiple contract versions are required when the client targets file is reviewed.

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

**Grain:** one accepted service request per canonical request ID. **Proposed primary key:** `request_id`.

One accepted service request per canonical request ID, joined to site and category dimensions. **Proposed logical foreign keys:** `site_key` references `dim_site.site_key`; `category_key` references `dim_category.category_key`.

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

**Grain:** one row per (`calendar_date`, `site_id`, `category`) combination. **Proposed logical key:** (`calendar_date`, `site_id`, `category`).

| Column | Type | Meaning |
|---|---|---|
| `calendar_date` | DATE | Snapshot date |
| `site_id` | VARCHAR | Site |
| `category` | VARCHAR | Category |
| `requests_raised` | BIGINT | Requests raised on the date |
| `requests_closed` | BIGINT | Requests completed on the date |
| `open_requests_end_of_day` | BIGINT | Requests raised on/before date and not completed by end of date |

### 4.12 `v_dashboard_summary`

**Grain:** a dashboard-level summary result; the view may return one summary row depending on its SQL definition. A view does not need a primary key unless its output is later designed at a grouped grain.

Dashboard view containing `total_requests`, `completed_requests`, `open_requests`, and `unallocated_requests`.

### 4.13 Logical keys and relationships summary

The following keys are proposed for documentation and design clarity. Confirm them against the actual implementation when the database is created. They are not a claim that constraints currently exist.

| Object | Proposed key / relationship |
|---|---|
| `raw_requests` | (`source_file`, `source_row_number`) identifies a source-row occurrence |
| `stg_requests` | No separate warehouse key is currently specified; source file and row number provide lineage |
| `rejected_requests` | (`source_file`, `source_row_number`) identifies the rejected source-row occurrence |
| `excluded_requests` | (`source_file`, `source_row_number`) identifies the excluded source-row occurrence |
| `run_log` | (`run_id`, `source_file`) identifies a file-processing event |
| `dim_site` | `site_key` primary key; `site_id` is the business label |
| `dim_category` | `category_key` primary key; `category` is the business label |
| `dim_calendar` | `calendar_date` primary key |
| `site_sla_targets` | (`site_id`, `priority`) proposed logical key, subject to review of target-file versioning |
| `fact_requests` | `request_id` primary key; `site_key` and `category_key` reference their dimensions |
| `daily_site_category` | (`calendar_date`, `site_id`, `category`) proposed composite key |
| `v_dashboard_summary` | View; no primary key specified |

`raw_requests`, `stg_requests`, `rejected_requests`, and `excluded_requests` retain source-row lineage through `source_file` and `source_row_number`. The fact table uses the canonical request identifier after duplicate handling. The daily aggregate is grouped by date, site, and category.

## 5. Row-check reason codes

This section documents all row-validation and exclusion reason codes identified in the current design and repository validation code.

Each reason code identifies why a record is rejected, excluded, or retained for review.

| Reason code | Description | Trigger condition | Disposition |
|---|---|---|---|
| `MISSING_REQUEST_ID` | Request identifier is missing. | The source field `REQ_NO` is blank. | REJECTED |
| `INVALID_RAISED_DATETIME` | Raised date/time is missing or invalid. | `RAISED_ON` is blank or cannot be parsed using supported source date formats. | REJECTED |
| `COMPLETION_BEFORE_RAISED` | Completion timestamp occurs before the raised timestamp. | `COMPLETED_ON` is earlier than `RAISED_ON`. | REVIEW |
| `DUPLICATE_REQUEST_CHANNEL` | A duplicate request record is identified across request channels. | A repeated `REQ_NO` represents app/phone copies of the same request under the documented business rule. | REJECTED |
| `EXCLUDED_TEST_RECORD` | Test records are not genuine service requests. | `CATEGORY` is marked as `TEST`. | EXCLUDED |
| `EXCLUDED_NON_SERVICE_CATEGORY` | Non-service categories are outside the service-request reporting scope. | Category represents an amenity booking or visitor pass. | EXCLUDED |
| `SCHEMA_ERROR` | General schema validation failure without identifiable failing row indices. | Pandera schema validation fails but the validation exception does not provide identifiable failing row indices. | REJECTED |
| `SCHEMA_VALIDATION_FAILED` | One or more records fail the defined schema validation. | Pandera identifies row indices associated with schema validation failures. | REJECTED |

### 5.1 Reason-code handling rules

1. Every reason code must have a unique identifier.
2. Every rejected or excluded record must retain its applicable reason code and reason detail.
3. Records classified as `REJECTED` must not enter the accepted analytical fact dataset.
4. Records classified as `EXCLUDED` must not contribute to service-request measures.
5. Records classified as `REVIEW` require review before their final analytical treatment is approved.
6. Source filename and source row number should be retained wherever available for traceability.
7. Multiple validation failures on the same record must follow an approved reason-code precedence rule.

### 5.2 Additional data-quality handling

- A blank site is retained as `UNALLOCATED`, not rejected.
- A blank completion timestamp is valid for requests that remain open.
- The treatment of records with completion timestamps earlier than raised timestamps requires business confirmation.
- Duplicate handling must identify which source copy is retained as the canonical request.
- Schema validation reason codes originate from the current Pandera validation implementation in `src/checks.py`.

**Pending clarification:** Confirm duplicate selection rules, review handling for invalid timestamp sequences, and whether multiple reason codes may be assigned to a single source record.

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

## 10. Documentation scope and items to confirm

This document is the Phase 1 design reference. It describes the intended tables, columns, row meanings, and logical relationships; it is not a requirement to build the full pipeline or dashboard during the documentation/setup week.

Before implementation, confirm the following against the complete client inputs and approved business rules:

- Whether all monthly CSV files use the same source headers as the November 2025 file. The `raw_requests` column list above is based on the supplied November 2025 header.
- Whether any additional non-personal source columns should be retained.
- Whether the client targets file requires effective dates, contract versions, or additional target fields.
- Whether the proposed keys and relationships match the final implementation.
- Whether the dashboard view is one overall summary row or a grouped summary; its exact SQL definition determines its output grain.

No additional tables are recommended at this stage. Keep the current table list unless a confirmed business requirement or source file demonstrates a need for another structure. Do not add unapproved priority mappings, SLA rules, working-hours rules, or penalty calculations.

## 11. Approval

| Reviewer | Status | Date | Notes |
|---|---|---|---|
| Mentor / Client | Pending | To be completed | Review and approve table design, reason codes, assumptions and open points. |
