-- VIEW: km_marketing_utm_term
WITH base AS (
    SELECT
        deal_id,
        pipeline_id,
        pipeline_name,
        stage_id,
        segment,
        utm_term,
        lead_source_group,
        DATE(created_at) AS created_date
    FROM `bi-analytics-251201.kommo_data.fact_deals`
    WHERE
        is_deleted = FALSE
        AND pipeline_id = 12984871
        AND IFNULL(lead_source_group, '') = 'meta'   -- ← если нужен именно Meta
),

agg AS (
    SELECT
        utm_term,
        created_date,
        DATE_TRUNC(created_date, MONTH) AS created_month,

        COUNT(*) AS leads,

        -- новые
        SUM(CASE WHEN stage_id = 100124127 THEN 1 ELSE 0 END) AS new_leads,

        -- сегменты
        SUM(CASE WHEN segment LIKE 'A%' THEN 1 ELSE 0 END) AS kval_a,
        SUM(CASE WHEN segment LIKE 'B%' THEN 1 ELSE 0 END) AS kval_b,
        SUM(CASE WHEN segment LIKE 'C%' THEN 1 ELSE 0 END) AS kval_c,
        SUM(CASE WHEN segment LIKE 'D%' THEN 1 ELSE 0 END) AS kval_d,
        SUM(CASE WHEN segment LIKE 'E%' THEN 1 ELSE 0 END) AS kval_e,

        -- qualified
        SUM(CASE
                WHEN segment LIKE 'A%'
                  OR segment LIKE 'B%'
                  OR segment LIKE 'C%'
             THEN 1 ELSE 0
        END) AS qualified_leads,

        -- trash
        SUM(CASE
                WHEN segment LIKE 'D%'
                  OR segment LIKE 'E%'
             THEN 1 ELSE 0
        END) AS trash_leads,

        -- НДЗ
        SUM(CASE WHEN stage_id = 100124131 THEN 1 ELSE 0 END) AS nedozvony,

        -- ждут оплату
        SUM(CASE WHEN stage_id = 100129031 THEN 1 ELSE 0 END) AS wait_for_payment,

        -- оплачено
        SUM(CASE WHEN stage_id = 100129035 THEN 1 ELSE 0 END) AS paid_deals

    FROM base
    GROUP BY
        utm_term,
        created_date
)

SELECT *
FROM agg