-- VIEW: v_manager_performance
WITH base AS (

SELECT
    deal_id,
    responsible_user_id,
    responsible_user_name,
    segment,
    stage_id,
    price,

    DATE(created_at) AS created_date,


FROM `bi-analytics-251201.kommo_data.fact_deals`

WHERE
    is_deleted = FALSE
    AND pipeline_id = 12984871
    AND IFNULL(lead_source_group,'') 
        NOT IN ('existing','referral_program')
    AND (payment_form IS NULL OR payment_form != 'Постоплата 50%')
    AND created_by != 14670647
    AND responsible_user_id != 14670647
)

SELECT

    created_date,

    responsible_user_id,
    responsible_user_name,

    COUNT(*) AS leads,

    SUM(
        CASE
            WHEN segment LIKE 'A%'
            OR segment LIKE 'B%'
            OR segment LIKE 'C%'
            THEN 1
            ELSE 0
        END
    ) AS qualified_leads,

    SUM(
        CASE
            WHEN stage_id = 100129035
            THEN 1
            ELSE 0
        END
    ) AS paid_deals,

    SUM(
        CASE
            WHEN stage_id = 100129035
            THEN price
            ELSE 0
        END
    ) AS revenue,

    SAFE_DIVIDE(
        SUM(CASE WHEN stage_id = 100129035 THEN 1 ELSE 0 END),
        COUNT(*)
    ) AS conversion_to_payment,

    SAFE_DIVIDE(
        SUM(CASE WHEN stage_id = 100129035 THEN price ELSE 0 END),
        SUM(CASE WHEN stage_id = 100129035 THEN 1 ELSE 0 END)
    ) AS avg_deal_value

FROM base

GROUP BY
    created_date,
    responsible_user_id,
    responsible_user_name