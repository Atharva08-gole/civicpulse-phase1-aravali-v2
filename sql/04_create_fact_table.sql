-- CivicPulse Phase 1
-- Create fact table

CREATE OR REPLACE TABLE fact_requests AS
SELECT
    c.request_id,

    ds.site_key,
    dc.category_key,
    dp.priority_key,

    dr.date_key AS raised_date_key,
    dcomp.date_key AS completed_date_key,

    c.raised_at,
    c.completed_at,

    c.status,
    c.source_file,

    CASE
        WHEN c.completed_at IS NOT NULL
         AND c.invalid_duration_flag = FALSE
        THEN DATE_DIFF('minute', c.raised_at, c.completed_at)
        ELSE NULL
    END AS closure_minutes,

    c.invalid_duration_flag

FROM clean_requests c

LEFT JOIN dim_site ds
    ON c.site_id = ds.site_id

LEFT JOIN dim_category dc
    ON c.category = dc.category

LEFT JOIN dim_priority dp
    ON c.priority = dp.priority

LEFT JOIN dim_date dr
    ON c.raised_at::DATE = dr.full_date

LEFT JOIN dim_date dcomp
    ON c.completed_at::DATE = dcomp.full_date;