# CivicPulse Phase 1 — DuckDB and Data Quality Design

**Document purpose:** Phase 1 warehouse and data-quality design reference  
**Project:** AEFS Service Analytics Platform  
**Business requirements reference:** AEFS Service Analytics Platform BRD v1.0  
**Database:** `data/warehouse/civicpulse.duckdb`  
**Status:** Design documented; pending items are explicitly identified below.

---

## 1. Purpose and source of truth

This document defines the proposed DuckDB warehouse structure, source-to-canonical field mapping, data-quality classifications, data lineage, and analytical objects for the CivicPulse service analytics platform.

Business requirements are based on the AEFS Service Analytics Platform BRD v1.0. Source-field details and implementation-status statements are based on the project information and repository implementation descriptions available for this phase.

This document distinguishes between:

- **Confirmed:** Supported by the currently documented source information or business requirements.
- **Proposed:** A design decision intended for implementation but not yet confirmed by client approval.
- **Pending:** Requires additional client data, clarification, or approval.
- **Implemented:** Reported as present in the current project implementation; this status should be verified against the repository before being treated as a tested result.

The document is a design reference. It does not claim that every proposed table, relationship, constraint, or business calculation has been implemented or tested.

## 2. Data flow and processing design

The intended processing flow is:

1. Monthly AEFS CSV files are placed in `data/raw/`. Original source files are not modified.
2. `src/loader.py` reads the source files while preserving source values as strings.
3. `src/checks.py` maps source columns to canonical fields, normalizes values, performs validation, and classifies records.
4. Records are separated into accepted, rejected, and excluded classifications.
5. `src/warehouse.py` prepares the DuckDB analytical structures, including staging, dimensions, facts, and daily aggregates.
6. `app/dashboard.py` reads approved analytical warehouse objects for reporting.

**Logical data flow:**

```text
Monthly AEFS CSV files
          |
          v
     raw_requests
          |
          v
   Source mapping and
   data-quality checks
          |
     +----+------------------+
     |           |            |
     v           v            v
 Accepted    Rejected     Excluded
     |           |            |
     v           |            |
 stg_requests    |            |
     |           |            |
     v           |            |
 Dimensions + Fact             |
     |                        |
     v                        |
 daily_site_category          |
     |                        |
     v                        |
 v_dashboard_summary          |
     |                        |
     v                        |
   Dashboard                  |
```

The diagram describes the logical design. It does not imply that every object is currently materialized or that every step has been independently tested.

**Database location:** `data/warehouse/civicpulse.duckdb`

## 3. Source-to-canonical mapping

The following mapping is based on the supplied November 2025 CSV header.

| AEFS source column | Canonical warehouse field | Data type | Treatment |
|---|---|---|---|
| `REQ_NO` | `request_id` | VARCHAR | Preserved as a string identifier |
| `RAISED_ON` | `raised_at` | TIMESTAMP | Parsed timestamp; required |
| `COMPLETED_ON` | `completed_at` | TIMESTAMP | Parsed timestamp; nullable for open requests |
| `CATEGORY` | `category` | VARCHAR | Trimmed and converted to uppercase |
| `SITE` | `site_id` | VARCHAR | Trimmed and converted to uppercase; blank becomes `UNALLOCATED` |
| `STATUS` | `status` | VARCHAR | Trimmed and converted to uppercase |
| `SOURCE` | `source_channel` | VARCHAR | Trimmed and converted to uppercase |
| `FLAT` | `flat_reference` | VARCHAR | Retained for traceability |
| `PRIORITY` | `priority_reported` | VARCHAR | Preserved as supplied; not treated as derived priority |
| `RESIDENT` | Not stored | — | Personal information excluded from DuckDB |
| `MOBILE` | Not stored | — | Personal information excluded from DuckDB |

Source identifiers are retained as strings to avoid losing formatting, leading zeros, or other identifier characteristics.

If later monthly files contain additional columns, their purpose, sensitivity, and retention requirement must be reviewed before they are added to the warehouse.

## 4. DuckDB objects and logical definitions

The warehouse design contains the following objects:

| Object | Type | Purpose |
|---|---|---|
| `raw_requests` | Raw table | Retain privacy-filtered source records for traceability |
| `stg_requests` | Staging table | Hold normalized, accepted, in-scope service requests |
| `rejected_requests` | Quality table | Retain records set aside by data-quality or deduplication checks |
| `excluded_requests` | Quality table | Retain out-of-scope records for audit and row accounting |
| `run_log` | Operational table | Record file-level processing events and row counts |
| `dim_site` | Dimension table | Store distinct normalized sites |
| `dim_category` | Dimension table | Store distinct normalized categories |
| `dim_calendar` | Dimension table | Store calendar attributes |
| `site_sla_targets` | Reference table | Store approved site/priority SLA targets when available |
| `fact_requests` | Fact table | Store accepted service requests for analysis |
| `daily_site_category` | Aggregate table | Store daily request measures by site and category |
| `v_dashboard_summary` | View | Provide dashboard-level summary measures |

The table definitions below describe the logical design. Proposed primary keys, foreign keys, and composite keys are design relationships; they do not establish that database constraints have already been created or tested.

### 4.1 `raw_requests`

**Purpose:** Retain source-shaped records for traceability while excluding personal fields.

**Grain:** One row per source CSV record.

**Proposed row identifier:** (`source_file`, `source_row_number`).

The table is based on the supplied November 2025 CSV header. The source values are stored as strings to preserve their original representation.

| Column | Proposed type | Description | Nullable |
|---|---|---|---|
| `source_file` | VARCHAR | Name of the source CSV file | No |
| `source_row_number` | BIGINT | Original row position within the source file | No |
| `REQ_NO` | VARCHAR | Original AEFS request reference | Yes |
| `RAISED_ON` | VARCHAR | Original raised date/time text | Yes |
| `COMPLETED_ON` | VARCHAR | Original completion date/time text | Yes |
| `CATEGORY` | VARCHAR | Original category text | Yes |
| `SITE` | VARCHAR | Original site text | Yes |
| `STATUS` | VARCHAR | Original status text | Yes |
| `SOURCE` | VARCHAR | Original source channel text | Yes |
| `FLAT` | VARCHAR | Original flat/tower reference | Yes |
| `PRIORITY` | VARCHAR | Original reported priority | Yes |

**Privacy rule:** `RESIDENT` and `MOBILE` must not be persisted in DuckDB.

**Source rule:** Additional source columns must not be added automatically. Review and document any new non-personal fields before retaining them.

### 4.2 `stg_requests`

**Purpose:** Provide normalized, accepted, in-scope records for analytical processing.

**Grain:** One accepted source record after normalization and the documented acceptance checks, before canonical fact-level deduplication is applied.

| Column | Proposed type | Description | Nullable |
|---|---|---|---|
| `request_id` | VARCHAR | Canonical AEFS request reference | No |
| `raised_at` | TIMESTAMP | Parsed request raised timestamp | No |
| `completed_at` | TIMESTAMP | Parsed completion timestamp | Yes |
| `category` | VARCHAR | Normalized category | No |
| `site_id` | VARCHAR | Normalized site or `UNALLOCATED` | No |
| `status` | VARCHAR | Normalized request status | Yes |
| `source_channel` | VARCHAR | Normalized source channel | Yes |
| `flat_reference` | VARCHAR | Flat/tower reference retained for traceability | Yes |
| `priority_reported` | VARCHAR | Priority value supplied by the source | Yes |
| `source_file` | VARCHAR | Source filename | No |
| `source_row_number` | BIGINT | Original source row number | No |
| `reason_code` | VARCHAR | Reserved quality field; empty for accepted records | Yes |
| `reason_detail` | VARCHAR | Additional quality explanation; empty for accepted records | Yes |
| `is_in_scope` | BOOLEAN | Indicates whether the record is in reporting scope | No |
| `request_date` | DATE | Date portion of `raised_at` | No |
| `completion_date` | DATE | Date portion of `completed_at` | Yes |
| `completion_hours` | DOUBLE | Elapsed wall-clock hours between raised and completed timestamps | Yes |
| `priority` | VARCHAR | Derived priority; NULL until approved mapping exists | Yes |
| `priority_mapping_status` | VARCHAR | Indicates whether approved priority mapping is available | No |

**Acceptance rules:**

- `request_id` must be present.
- `raised_at` must be parseable.
- Test and non-service categories must not enter the accepted service-request dataset.
- Duplicate handling must follow the approved canonical request selection rule.
- A missing completion timestamp is valid for an open request.
- A blank site is normalized to `UNALLOCATED`.

The staging table is not the final deduplicated fact table. The fact table represents one canonical accepted request per request ID.

### 4.3 `rejected_requests`

**Purpose:** Retain source records that fail a mandatory data-quality check or are set aside by the deduplication rule.

**Grain:** One rejected source-record occurrence.

The table uses the normalized record structure defined for `stg_requests`, including:

- `request_id`
- `raised_at`
- `completed_at`
- `category`
- `site_id`
- `status`
- `source_channel`
- `flat_reference`
- `priority_reported`
- `source_file`
- `source_row_number`
- `reason_code`
- `reason_detail`
- `is_in_scope`
- `request_date`
- `completion_date`
- `completion_hours`
- `priority`
- `priority_mapping_status`

Values that cannot be parsed or identified may be NULL where appropriate.

**Required handling:**

- Every rejected row must have a reason code and a meaningful reason detail.
- Source filename and source row number must be retained wherever available.
- Rejected records must not enter `fact_requests`.
- Duplicate copies set aside by the canonical deduplication rule must remain traceable.

A file-level schema failure that cannot identify individual rows must be recorded as a file-level processing failure, rather than being represented as an invented row-level rejection.

### 4.4 `excluded_requests`

**Purpose:** Retain records that are not service requests within the reporting scope.

**Grain:** One source-record occurrence classified as out of scope.

The table uses the same normalized record structure as `rejected_requests`, including source lineage and quality fields.

| Reason code | Meaning |
|---|---|
| `EXCLUDED_TEST_RECORD` | The category is marked `TEST`; these records are not genuine service requests for reporting. |
| `EXCLUDED_NON_SERVICE_CATEGORY` | The record represents an amenity booking or visitor pass and is outside service-request reporting scope. |

**Required handling:**

- Every excluded row must have an exclusion reason code and reason detail.
- Excluded records must not contribute to service-request measures.
- Source filename and source row number must be retained wherever available.
- Excluded records remain available for audit and row accounting.

### 4.5 `run_log`

**Purpose:** Record file-level processing history and reconciliation counts.

**Grain:** One source-file processing event within one pipeline run.

**Proposed logical identifier:** (`run_id`, `source_file`).

| Column | Proposed type | Description | Nullable |
|---|---|---|---|
| `run_id` | VARCHAR | Identifier for one pipeline execution | No |
| `source_file` | VARCHAR | Monthly source filename | No |
| `rows_read` | BIGINT | Number of source rows read | No |
| `rows_loaded` | BIGINT | Number of accepted in-scope records | No |
| `rows_set_aside` | BIGINT | Number of rejected plus excluded records | No |
| `started_at` | TIMESTAMP | File-processing start timestamp | No |
| `completed_at` | TIMESTAMP | File-processing completion timestamp | Yes |
| `duration_seconds` | DOUBLE | File-processing duration in seconds | Yes |
| `run_status` | VARCHAR | Processing status, such as success or failure | No |
| `notes` | VARCHAR | Non-sensitive processing note | Yes |

For a successfully processed file with complete row classification:

`rows_read = rows_loaded + rows_set_aside`

where:

`rows_set_aside = rejected rows + excluded rows`

A file that fails before all rows can be classified must be marked as failed or incomplete. It must not be presented as a successfully reconciled file.

### 4.6 `dim_site`

**Purpose:** Store distinct normalized site values for analytical grouping.

**Grain:** One row per distinct normalized site, including `UNALLOCATED` when present.

**Proposed primary key:** `site_key`.

| Column | Proposed type | Description | Nullable |
|---|---|---|---|
| `site_key` | BIGINT | Generated warehouse site key | No |
| `site_id` | VARCHAR | Normalized site label | No |

`site_id` is the business identifier. `site_key` is the warehouse dimension key.

### 4.7 `dim_category`

**Purpose:** Store distinct normalized service-request categories.

**Grain:** One row per distinct normalized category.

**Proposed primary key:** `category_key`.

| Column | Proposed type | Description | Nullable |
|---|---|---|---|
| `category_key` | BIGINT | Generated warehouse category key | No |
| `category` | VARCHAR | Normalized category label | No |

### 4.8 `dim_calendar`

**Purpose:** Provide calendar attributes for date-based analysis.

**Grain:** One row per calendar date.

**Proposed primary key:** `calendar_date`.

| Column | Proposed type | Description | Nullable |
|---|---|---|---|
| `calendar_date` | DATE | Calendar date | No |
| `calendar_year` | INTEGER | Calendar year | No |
| `calendar_month` | INTEGER | Calendar month number | No |
| `month_name` | VARCHAR | Calendar month name | No |
| `day_of_month` | INTEGER | Day number within the month | No |
| `day_of_week` | INTEGER | Day of week | No |

The date dimension supports calendar grouping and reporting. Its exact date range is determined by the reporting period and source data.

### 4.9 `site_sla_targets`

**Purpose:** Store approved site- and priority-specific SLA targets and penalty parameters.

**Grain:** One row per approved site and priority target combination.

**Proposed logical key:** (`site_id`, `priority`).

| Column | Proposed type | Description | Nullable |
|---|---|---|---|
| `site_id` | VARCHAR | Site to which the target applies | No |
| `priority` | VARCHAR | Approved request priority | No |
| `target_hours` | DOUBLE | Contractual allowed time | Yes |
| `working_hours_only` | BOOLEAN | Indicates whether the SLA clock uses working hours only | Yes |
| `penalty_rate` | DOUBLE | Approved contractual penalty rate | Yes |
| `monthly_penalty_cap` | DOUBLE | Approved monthly penalty cap | Yes |
| `source_file` | VARCHAR | Source targets filename | Yes |
| `target_status` | VARCHAR | Target mapping/approval status | No |

**Status:** Pending receipt and review of the actual client targets file.

These are proposed canonical warehouse fields, not verified source-workbook headers. The actual targets workbook must be inspected before finalizing the mapping.

If the client file contains effective dates, contract versions, or multiple target versions, the proposed logical key must be revised to include the appropriate versioning fields.

No SLA or penalty calculation should be treated as approved until the relevant client rules and target values are confirmed.

### 4.10 `fact_requests`

**Purpose:** Store canonical accepted service requests for analytical reporting.

**Grain:** One accepted service request per canonical `request_id`.

**Proposed primary key:** `request_id`.

**Proposed foreign keys:**

- `site_key` references `dim_site.site_key`.
- `category_key` references `dim_category.category_key`.

| Column | Proposed type | Description | Nullable |
|---|---|---|---|
| `request_id` | VARCHAR | Canonical request identifier | No |
| `raised_at` | TIMESTAMP | Request raised timestamp | No |
| `completed_at` | TIMESTAMP | Request completion timestamp | Yes |
| `request_date` | DATE | Date the request was raised | No |
| `completion_date` | DATE | Date the request was completed | Yes |
| `site_key` | BIGINT | Site dimension key | No |
| `category_key` | BIGINT | Category dimension key | No |
| `site_id` | VARCHAR | Normalized site label | No |
| `category` | VARCHAR | Normalized category label | No |
| `status` | VARCHAR | Normalized request status | Yes |
| `source_channel` | VARCHAR | Source channel | Yes |
| `flat_reference` | VARCHAR | Flat/tower reference for restricted traceability | Yes |
| `priority_reported` | VARCHAR | Priority supplied by the source | Yes |
| `priority` | VARCHAR | Approved derived priority | Yes |
| `priority_mapping_status` | VARCHAR | Priority mapping status | No |
| `completion_hours` | DOUBLE | Elapsed wall-clock completion hours | Yes |
| `target_hours` | DOUBLE | Approved applicable SLA target | Yes |
| `completed_within_sla` | BOOLEAN | SLA compliance result under approved rules | Yes |
| `is_sla_breach` | BOOLEAN | SLA breach indicator under approved rules | Yes |
| `penalty_exposure` | DOUBLE | Calculated penalty exposure under approved rules | Yes |
| `source_file` | VARCHAR | Source filename for lineage | No |

**Important calculation distinction:** `completion_hours` is elapsed wall-clock time. It is not contractual SLA time unless the approved SLA rules explicitly define it that way.

The SLA-related columns remain NULL or unavailable until approved priority mapping, target values, working-hours rules, and penalty rules are supplied.

The fact table represents the canonical request after duplicate handling. It must not contain multiple canonical rows for the same `request_id`.

### 4.11 `daily_site_category`

**Purpose:** Provide daily request measures grouped by site and category.

**Grain:** One row per (`calendar_date`, `site_id`, `category`) combination represented in the aggregate.

**Proposed logical key:** (`calendar_date`, `site_id`, `category`).

| Column | Proposed type | Description | Nullable |
|---|---|---|---|
| `calendar_date` | DATE | Reporting/snapshot date | No |
| `site_id` | VARCHAR | Normalized site label | No |
| `category` | VARCHAR | Normalized category label | No |
| `requests_raised` | BIGINT | Requests raised on the calendar date | No |
| `requests_closed` | BIGINT | Requests completed on the calendar date | No |
| `open_requests_end_of_day` | BIGINT | Requests raised on or before the date and not completed by the end of that date | No |

The end-of-day open measure is a snapshot measure, not simply the number of requests with an open status in the source file.

The exact treatment of completion timestamps on the reporting date must consistently follow the end-of-day cutoff used by the aggregation logic.

### 4.12 `v_dashboard_summary`

**Purpose:** Provide a dashboard-facing summary of service-request measures.

**Grain:** One overall summary row, if the view is defined without grouping dimensions.

**Object type:** View; no primary key is required for the proposed overall-summary design.

| Output column | Proposed type | Description |
|---|---|---|
| `total_requests` | BIGINT | Total canonical accepted service requests |
| `completed_requests` | BIGINT | Accepted requests classified as completed under the approved status logic |
| `open_requests` | BIGINT | Accepted requests classified as open under the approved status logic |
| `unallocated_requests` | BIGINT | Accepted requests assigned to `UNALLOCATED` |

The precise SQL definition determines the actual output grain and calculations. If grouping dimensions are later added, the grain and output documentation must be updated accordingly.

The dashboard should use explicit approved columns rather than unrestricted `SELECT *` queries, particularly for objects containing traceability fields.

### 4.13 Logical keys and relationships summary

| Object | Proposed key / relationship |
|---|---|
| `raw_requests` | (`source_file`, `source_row_number`) identifies a source-row occurrence |
| `stg_requests` | (`source_file`, `source_row_number`) provides source-row lineage |
| `rejected_requests` | (`source_file`, `source_row_number`) identifies a rejected occurrence |
| `excluded_requests` | (`source_file`, `source_row_number`) identifies an excluded occurrence |
| `run_log` | (`run_id`, `source_file`) identifies a file-processing event |
| `dim_site` | `site_key` primary key; `site_id` is the business label |
| `dim_category` | `category_key` primary key; `category` is the business label |
| `dim_calendar` | `calendar_date` primary key |
| `site_sla_targets` | (`site_id`, `priority`) proposed logical key, subject to target-file review |
| `fact_requests` | `request_id` primary key; `site_key` and `category_key` reference dimensions |
| `daily_site_category` | (`calendar_date`, `site_id`, `category`) proposed composite key |
| `v_dashboard_summary` | View; no primary key specified |

**Relationship notes:**

- Raw, staging, rejected, and excluded records retain source-row lineage through `source_file` and `source_row_number`.
- The fact table contains one canonical accepted row per `request_id`.
- Site and category dimension keys connect the fact table to their corresponding dimensions.
- Calendar attributes are available through `dim_calendar`; the exact fact-to-calendar relationship must be defined in the implementation if a date key or explicit join is required.
- The daily aggregate is grouped by calendar date, site, and category.
- The SLA target relationship is based on site and approved priority and remains pending target-file review.

## 5. Row-check reason codes

This section documents the reason codes identified in the current design and validation implementation description.

A reason code explains why a record is rejected, excluded, or retained for review. Each code must have a unique name, a defined trigger, and a documented disposition.

### 5.1 Reason-code catalogue

| Reason code | Description | Trigger condition | Disposition |
|---|---|---|---|
| `MISSING_REQUEST_ID` | The source request identifier is missing. | `REQ_NO` is blank or contains only whitespace. | REJECTED |
| `INVALID_RAISED_DATETIME` | The raised date/time is missing or invalid. | `RAISED_ON` is blank or cannot be parsed using the supported source date formats. | REJECTED |
| `COMPLETION_BEFORE_RAISED` | The completion timestamp occurs before the raised timestamp. | Both timestamps are parseable and `COMPLETED_ON` is earlier than `RAISED_ON`. | REVIEW |
| `DUPLICATE_REQUEST_CHANNEL` | A repeated request record is set aside as a duplicate. | A repeated `REQ_NO` is identified as another source-channel copy of the same request under the approved deduplication rule. | REJECTED — duplicate copy |
| `EXCLUDED_TEST_RECORD` | Test records are not genuine service requests for reporting. | `CATEGORY` is marked as `TEST` after normalization. | EXCLUDED |
| `EXCLUDED_NON_SERVICE_CATEGORY` | The record belongs to a category outside service-request reporting scope. | The normalized category represents an amenity booking or visitor pass. | EXCLUDED |
| `SCHEMA_ERROR` | A schema-level validation failure occurs without identifiable failing row indices. | Schema validation fails, but the exception does not provide identifiable source-row indices. | FILE-LEVEL FAILURE; do not invent row-level rejected records |
| `SCHEMA_VALIDATION_FAILED` | One or more identifiable source rows fail schema validation. | Schema validation identifies failing row indices that can be mapped to source records. | REJECTED — identified failing rows |

**Important distinction:** `SCHEMA_ERROR` and `SCHEMA_VALIDATION_FAILED` describe different failure scopes. A failure without row indices cannot reliably identify individual rejected records. It should therefore be recorded at the file/run level unless the implementation provides a reliable row mapping.

### 5.2 Reason-code handling rules

1. Every reason code must have one unique identifier and one documented meaning.
2. Every rejected or excluded row must retain its applicable reason code and reason detail.
3. Rejected records must not enter the accepted analytical fact dataset.
4. Excluded records must not contribute to service-request measures.
5. Records classified as `REVIEW` must not silently enter final analytical measures until their treatment is approved.
6. Source filename and source row number must be retained wherever available.
7. File-level failures must be distinguished from row-level failures.
8. Multiple validation failures on one source row must follow a consistent reason-code assignment rule.
9. Deduplication must preserve the source lineage of both the retained canonical record and the duplicate copies set aside.
10. The same source record must not be counted more than once in row-accounting totals.

### 5.3 Additional data-quality rules

| Condition | Documented treatment |
|---|---|
| Blank request ID | Reject with `MISSING_REQUEST_ID` |
| Missing or invalid raised timestamp | Reject with `INVALID_RAISED_DATETIME` |
| Missing completion timestamp | Valid for an open request |
| Completion earlier than raised timestamp | Retain for review; final treatment requires approval |
| Blank site | Normalize to `UNALLOCATED` |
| Test category | Exclude with `EXCLUDED_TEST_RECORD` |
| Amenity booking or visitor pass | Exclude with `EXCLUDED_NON_SERVICE_CATEGORY` |
| Duplicate request ID | Retain one canonical record and set aside duplicate copies under the approved rule |
| Schema validation failure with identifiable rows | Reject identifiable failing rows |
| Schema validation failure without identifiable rows | Record a file-level failure; do not fabricate row-level classifications |

### 5.4 Pending data-quality decisions

The following business decisions require confirmation:

- Which source copy is retained when the same request ID appears across multiple channels?
- What tie-breaker is used if multiple copies have different timestamps or statuses?
- Are duplicate request IDs always duplicates, or can a request ID legitimately recur?
- Are records with completion-before-raised timestamps excluded, rejected, or corrected after review?
- Can one row receive multiple reason codes, or must one primary reason code be selected?
- Does the current validation implementation record file-level schema failures separately from row-level rejects?

Until approved, these decisions must not be presented as confirmed client rules.

## 6. Current input inventory and reconciliation

The currently documented development workspace contains eight monthly CSV files covering November 2025 through June 2026.

**Reported development dataset:**

| Classification | Rows |
|---|---:|
| Accepted service requests | 15,279 |
| Rejected / duplicate rows | 812 |
| Excluded non-service rows | 3,025 |
| **Total accounted for** | **19,116** |

Reconciliation:

`15,279 + 812 + 3,025 = 19,116`

The figures above describe the reported current development dataset and classification results. They are not a claim that the full BRD dataset has been received or that the results have been independently re-executed for this document.

The BRD is reported to specify twelve monthly files and 31,722 rows for November 2025 through October 2026.

The following inputs are still missing from the documented workspace:

- Four remaining monthly CSV files.
- The client site targets file.

The dataset is therefore partial. Counts, quality results, and analytical measures must be recalculated after all required client files are received and validated.

## 7. Business rules and implementation status

The following table distinguishes reported current implementation from pending client decisions.

| BRD rule / requirement | Status | Notes |
|---|---|---|
| Original raw files are never edited | Implemented — reported | Loader reads source files without modifying them |
| Raw files stay out of Git | Implemented — reported | `.gitignore` is described as excluding local data; verify the committed ignore rules |
| Resident and mobile fields are not stored in DuckDB | Implemented — reported | `RESIDENT` and `MOBILE` are excluded from the documented mapping |
| Missing site is represented as `UNALLOCATED` | Implemented — reported | Blank site values are normalized |
| TEST rows are excluded | Implemented — reported | Test category is outside reporting scope |
| Amenity bookings and visitor passes are excluded | Implemented — reported | Excluded from service-request measures |
| Duplicate request numbers are counted once | Implemented — reported | Canonical deduplication is described; selection rule requires confirmation |
| Per-file run log and row reconciliation | Implemented — reported | File-level counts are documented |
| Request, site, category, and calendar structures | Implemented — reported | Verify exact table definitions against the current database code |
| Daily opened, closed, and end-of-day open measures | Implemented — reported | Verify aggregation definitions and date cutoff |
| Category determines priority | Pending | Requires client-approved category-to-priority mapping |
| Site/priority SLA targets | Pending | Requires actual targets file and contract rules |
| Working-hours calculations | Pending | Requires target file and client clarification |
| Penalty exposure and monthly cap | Pending | Requires approved target values and calculation rules |
| Time on hold | Not calculable from current documented source | Source does not provide the required hold-duration history |
| Emergency response time | Not calculable from current documented source | Required response timestamp is not available |

**Status interpretation:**

- **Implemented — reported:** Described as implemented in the current project information; verify against the actual repository and test results before claiming independently validated completion.
- **Pending:** Requires client data or business approval.
- **Not calculable:** Required source information is not available in the documented input.

## 8. Privacy and dashboard design

### 8.1 Data minimization

The warehouse design excludes resident names and mobile numbers from DuckDB.

The following fields have different handling requirements:

| Field | Handling |
|---|---|
| `RESIDENT` | Excluded from DuckDB |
| `MOBILE` | Excluded from DuckDB |
| `FLAT` / `flat_reference` | Retained for traceability; restrict access |
| `source_file` | Retained for lineage |
| `source_row_number` | Retained for lineage |
| Request and operational fields | Retained as required for service analytics |

### 8.2 Dashboard access

The general dashboard should use explicit field selection and approved analytical views or tables.

- Do not expose resident names or mobile numbers.
- Do not expose flat references in general dashboard summaries.
- Restrict request-level flat-reference access to an appropriately authorized report if required.
- Avoid unrestricted `SELECT *` queries against staging, rejected, or other objects containing traceability fields.
- Ensure rejected and excluded records are not inadvertently included in service-request measures.

The presence of privacy-safe fields in the warehouse does not, by itself, establish that every dashboard query or access path is privacy-safe. Dashboard query selection and access restrictions must be checked separately.

## 9. Refresh and idempotency design

The documented pipeline design rebuilds analytical data tables from the CSV files currently present in `data/raw/`.

The intended behaviour is:

1. Read the current raw-file set.
2. Reapply source mapping and validation.
3. Recalculate accepted, rejected, and excluded classifications.
4. Rebuild analytical warehouse objects.
5. Record file-level execution information in `run_log`.

Rerunning the same input set should not append duplicate fact records because the analytical data is rebuilt rather than incrementally appended.

Replacing or correcting a monthly source file and rebuilding recalculates the warehouse from the current raw-file set.

The run log is intended to retain file-level execution history. Its persistence behaviour must be distinguished from the rebuild behaviour of analytical tables.

## 10. Documentation scope, assumptions, and dependencies

This document is the Phase 1 design reference for the DuckDB warehouse and data-quality classification.

The following items remain dependent on client inputs or approval:

| Item | Current position | Required next step |
|---|---|---|
| Monthly CSV consistency | November 2025 header used as the documented source reference | Check all remaining monthly headers |
| Additional source columns | Not automatically retained | Review purpose and sensitivity before adding |
| Client targets workbook | Not available in the documented workspace | Obtain and inspect actual workbook |
| SLA target mapping | Proposed canonical structure only | Map actual source fields and obtain approval |
| Priority mapping | Pending | Obtain approved category-to-priority mapping |
| Working-hours rules | Pending | Confirm contractual clock rules |
| Penalty calculations | Pending | Confirm rates, caps, and calculation method |
| Duplicate selection | Pending clarification | Confirm canonical-record selection and tie-breaker |
| Invalid timestamp sequence | Review treatment proposed | Obtain business approval |
| Multiple reason codes | Precedence not yet approved | Confirm primary-code or multiple-code handling |
| Fact/dimension constraints | Logical relationships documented | Verify implemented keys and relationships |
| Dashboard view grain | Proposed one-row summary | Verify exact SQL definition |
| Privacy controls | Design requirements documented | Verify dashboard field selection and access restrictions |

No additional warehouse tables are recommended at this stage. Keep the current object list unless a confirmed business requirement or source file demonstrates a need for another structure.

Do not add unapproved priority mappings, SLA rules, working-hours rules, or penalty calculations.

## 11. Approval

| Reviewer | Status | Date | Notes |
|---|---|---|---|
| Mentor / Client | Pending | To be completed | Review and approve warehouse design, reason codes, assumptions, and outstanding business rules. |

**Phase 1 documentation completion criteria**

The design is ready for review when:

- All planned warehouse objects and their grains are documented.
- Every documented column has a proposed type and description.
- Logical keys and relationships are identified.
- Source lineage and privacy treatment are documented.
- Accepted, rejected, excluded, and file-level failure handling are distinguished.
- Every identified reason code has a unique name, trigger, and disposition.
- Reported dataset counts reconcile.
- Pending business decisions and missing client inputs are clearly identified.
- Implementation status is not overstated.

**End of document.**
