-- VIEW: v_stage_duration
WITH base AS (
    SELECT
        deal_id,
        stage_after_name AS stage_name,
        created_at
    FROM `bi-analytics-251201.kommo_data.stage_history`
    WHERE synthetic = FALSE
),

calc AS (
    SELECT
        deal_id,
        stage_name,
        created_at,

        LEAD(created_at) OVER(
            PARTITION BY deal_id
            ORDER BY created_at
        ) AS next_created_at

    FROM base
)

SELECT
    deal_id,
    stage_name,

    created_at AS entered_at,
    next_created_at AS exited_at,

    TIMESTAMP_DIFF(
        COALESCE(next_created_at, CURRENT_TIMESTAMP()),
        created_at,
        HOUR
    ) AS duration_hours,

    TIMESTAMP_DIFF(
        COALESCE(next_created_at, CURRENT_TIMESTAMP()),
        created_at,
        HOUR
    ) / 24.0 AS duration_days

FROM calc