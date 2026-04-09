-- VIEW: G_km_marketing_main
WITH base AS (
    SELECT
        deal_id,
        pipeline_id,
        pipeline_name,
        stage_id,
        segment,
        utm_term,
        created_by,
        responsible_user_id,
        lead_source_group AS lead_source,
        DATE(created_at) AS created_date,
        DATE_TRUNC(DATE(created_at), MONTH) AS created_month
    FROM `bi-analytics-251201.kommo_data.fact_deals`
    WHERE
        is_deleted = FALSE
        AND pipeline_id = 12984871
        AND IFNULL(lead_source_group, '')
            NOT IN ('existing', 'referral_program')
        AND (payment_form IS NULL OR payment_form != 'Постоплата 50%')
        AND created_by != 14670647
        AND responsible_user_id != 14670647
),

agg AS (
    SELECT
        pipeline_id,
        pipeline_name,
        lead_source,
        utm_term,
        created_date,
        created_month,

        COUNT(*) AS leads,

        SUM(CASE WHEN stage_id = 100124127 THEN 1 ELSE 0 END) AS new_leads,

        SUM(CASE WHEN segment LIKE 'A%' THEN 1 ELSE 0 END) AS kval_a,
        SUM(CASE WHEN segment LIKE 'B%' THEN 1 ELSE 0 END) AS kval_b,
        SUM(CASE WHEN segment LIKE 'C%' THEN 1 ELSE 0 END) AS kval_c,
        SUM(CASE WHEN segment LIKE 'D%' THEN 1 ELSE 0 END) AS kval_d,
        SUM(CASE WHEN segment LIKE 'E%' THEN 1 ELSE 0 END) AS kval_e,

        SUM(CASE
                WHEN segment LIKE 'A%'
                  OR segment LIKE 'B%'
                  OR segment LIKE 'C%'
             THEN 1 ELSE 0
        END) AS qualified_leads,

        SUM(CASE
                WHEN segment LIKE 'D%'
                  OR segment LIKE 'E%'
             THEN 1 ELSE 0
        END) AS trash_leads,

        SUM(CASE WHEN stage_id = 100124131 THEN 1 ELSE 0 END) AS nedozvony,
        SUM(CASE WHEN stage_id = 100129031 THEN 1 ELSE 0 END) AS wait_for_payment,
        SUM(CASE WHEN stage_id = 100129035 THEN 1 ELSE 0 END) AS paid_deals

    FROM base
    GROUP BY
        pipeline_id,
        pipeline_name,
        lead_source,
        utm_term,
        created_date,
        created_month
)

SELECT *
FROM agg