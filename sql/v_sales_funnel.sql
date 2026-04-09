-- VIEW: v_sales_funnel
WITH base AS (

SELECT
    deal_id,
    stage_id,
    stage_name,
    price,
    DATE(created_at) AS created_date

FROM `bi-analytics-251201.kommo_data.fact_deals`

WHERE
    is_deleted = FALSE
    AND pipeline_id = 12984871
    AND IFNULL(lead_source_group,'')
        NOT IN ('existing','referral_program')
    AND (payment_form IS NULL OR payment_form != 'Постоплата 50%')
    AND created_by != 14670647
    AND responsible_user_id != 14670647
),

stage_counts AS (

SELECT
    stage_id,
    stage_name,
    COUNT(DISTINCT deal_id) AS deals_in_stage
FROM base
GROUP BY
    stage_id,
    stage_name
),

stage_order AS (

SELECT
    stage_id,
    stage_name,
    deals_in_stage,

    ROW_NUMBER() OVER (
        ORDER BY stage_id
    ) AS stage_position

FROM stage_counts
)

SELECT

    stage_id,
    stage_name,
    stage_position,

    SUM(deals_in_stage)
        OVER (
            ORDER BY stage_position DESC
        ) AS funnel_deals

FROM stage_order
ORDER BY stage_position