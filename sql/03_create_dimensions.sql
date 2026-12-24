-- CivicPulse Phase 1
-- Create dimension tables

-- 1. Site dimension
CREATE OR REPLACE TABLE dim_site AS
SELECT
    ROW_NUMBER() OVER (ORDER BY site_id) AS site_key,
    site_id
FROM (
    SELECT DISTINCT site_id
    FROM clean_requests
    WHERE site_id IS NOT NULL
);

-- 2. Category dimension
CREATE OR REPLACE TABLE dim_category AS
SELECT
    ROW_NUMBER() OVER (ORDER BY category) AS category_key,
    category
FROM (
    SELECT DISTINCT category
    FROM clean_requests
    WHERE category IS NOT NULL
);

-- 3. Priority dimension
CREATE OR REPLACE TABLE dim_priority AS
SELECT
    ROW_NUMBER() OVER (ORDER BY priority) AS priority_key,
    priority
FROM (
    SELECT DISTINCT priority
    FROM clean_requests
    WHERE priority IS NOT NULL
);

-- 4. Date dimension
CREATE OR REPLACE TABLE dim_date AS
WITH date_range AS (
    SELECT
        LEAST(
            MIN(raised_at::DATE),
            MIN(completed_at::DATE)
        ) AS min_date,

        GREATEST(
            MAX(raised_at::DATE),
            MAX(completed_at::DATE)
        ) AS max_date
    FROM clean_requests
),
dates AS (
    SELECT
        UNNEST(GENERATE_SERIES(min_date, max_date, INTERVAL 1 DAY))::DATE AS full_date
    FROM date_range
)
SELECT
    ROW_NUMBER() OVER (ORDER BY full_date) AS date_key,
    full_date,
    EXTRACT(YEAR FROM full_date) AS year,
    EXTRACT(MONTH FROM full_date) AS month,
    MONTHNAME(full_date) AS month_name,
    EXTRACT(QUARTER FROM full_date) AS quarter,
    EXTRACT(DAY FROM full_date) AS day,
    DAYNAME(full_date) AS day_name
FROM dates;