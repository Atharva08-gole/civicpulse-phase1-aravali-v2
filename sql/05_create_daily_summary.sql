-- CivicPulse Phase 1
-- Daily request summary

CREATE OR REPLACE TABLE daily_request_summary AS

WITH daily_raised AS (
    SELECT
        raised_at::DATE AS report_date,
        site_key,
        COUNT(*) AS requests_raised
    FROM fact_requests
    GROUP BY report_date, site_key
),

daily_completed AS (
    SELECT
        completed_at::DATE AS report_date,
        site_key,
        COUNT(*) AS requests_completed
    FROM fact_requests
    WHERE completed_at IS NOT NULL
    GROUP BY report_date, site_key
),

daily_dates AS (
    SELECT report_date, site_key FROM daily_raised
    UNION
    SELECT report_date, site_key FROM daily_completed
)

SELECT
    d.report_date,
    d.site_key,
    COALESCE(r.requests_raised, 0) AS requests_raised,
    COALESCE(c.requests_completed, 0) AS requests_completed

FROM daily_dates d

LEFT JOIN daily_raised r
    ON d.report_date = r.report_date
    AND d.site_key = r.site_key

LEFT JOIN daily_completed c
    ON d.report_date = c.report_date
    AND d.site_key = c.site_key;