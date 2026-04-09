-- VIEW: v_stage_duration_managers
WITH base AS (
    SELECT
        sh.deal_id,
        sh.stage_after_name AS stage_name,
        sh.created_at,
        d.responsible_user_name

    FROM `bi-analytics-251201.kommo_data.stage_history` sh
    LEFT JOIN `bi-analytics-251201.kommo_data.fact_deals` d
        ON sh.deal_id = d.deal_id

    WHERE sh.synthetic = FALSE
),

calc AS (
    SELECT
        deal_id,
        responsible_user_name,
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
    responsible_user_name,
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