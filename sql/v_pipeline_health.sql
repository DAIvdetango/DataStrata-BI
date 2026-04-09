-- VIEW: v_pipeline_health
WITH base AS (
    SELECT
        deal_id,
        stage_id,
        stage_name,
        price,
        created_at,
        DATE_DIFF(CURRENT_DATE(), DATE(created_at), DAY) AS deal_age_days
    FROM `bi-analytics-251201.kommo_data.fact_deals`
    WHERE
        is_deleted = FALSE
        AND pipeline_id = 12984871
        AND IFNULL(lead_source_group, '') 
            NOT IN ('existing','referral_program')
        AND (payment_form IS NULL OR payment_form != 'Постоплата 50%')
        AND created_by != 14670647
        AND responsible_user_id != 14670647
)

SELECT

    stage_id,
    stage_name,

    COUNT(*) AS deals_in_stage,

    AVG(deal_age_days) AS avg_deal_age_days,

    SUM(
        CASE
            WHEN stage_id = 100129035
            THEN price
            ELSE 0
        END
    ) AS revenue,

    SUM(
        CASE
            WHEN stage_id = 100129035
            THEN 1
            ELSE 0
        END
    ) AS paid_deals

FROM base

GROUP BY
    stage_id,
    stage_name