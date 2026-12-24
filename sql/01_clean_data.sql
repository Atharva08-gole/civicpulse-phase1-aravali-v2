
-- CivicPulse Phase 1
-- Step 1: Clean and standardise staging data.
-- Original stg_requests table remains unchanged.

CREATE OR REPLACE TABLE clean_requests AS

WITH parsed_dates AS (
    SELECT
        request_id,

        TRY_STRPTIME(
            RAISED_ON,
            [
                '%d/%m/%Y %H:%M',
                '%d-%m-%Y %H:%M',
                '%d/%m/%y %I:%M %p',
                '%Y-%m-%dT%H:%M:%S',
                '%Y-%m-%dT%H:%M'
            ]
        ) AS raised_at,

        TRY_STRPTIME(
            COMPLETED_ON,
            [
                '%d/%m/%Y %H:%M',
                '%d-%m-%Y %H:%M',
                '%d/%m/%y %I:%M %p',
                '%Y-%m-%dT%H:%M:%S',
                '%Y-%m-%dT%H:%M'
            ]
        ) AS completed_at,

        CATEGORY,
        site_id,
        UPPER(TRIM(status)) AS status,
        SOURCE,
        UPPER(TRIM(priority)) AS priority,
        source_file

    FROM stg_requests
)

SELECT
    TRIM(request_id) AS request_id,
    raised_at,
    completed_at,
    UPPER(TRIM(CATEGORY)) AS category,
    UPPER(TRIM(site_id)) AS site_id,
    status,
    TRIM(SOURCE) AS source,
    priority,
    source_file

FROM parsed_dates;
