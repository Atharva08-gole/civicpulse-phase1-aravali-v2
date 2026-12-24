ALTER TABLE clean_requests
ADD COLUMN IF NOT EXISTS invalid_duration_flag BOOLEAN;

UPDATE clean_requests
SET invalid_duration_flag =
    CASE
        WHEN raised_at IS NOT NULL
         AND completed_at IS NOT NULL
         AND completed_at < raised_at
        THEN TRUE
        ELSE FALSE
    END;