-- VIEW: v_km_partner_marketing_report
WITH base AS (
    SELECT
        deal_id,
        utm_campaign                 AS partner_name,
        segment,
        stage_id,
        stage_name,
        price,
        created_at,
        DATE(created_at)             AS created_date,
        DATE_TRUNC(DATE(created_at), MONTH) AS created_month

    FROM `bi-analytics-251201.kommo_data.fact_deals`

    WHERE
        is_deleted = FALSE
        AND pipeline_id = 12984871
        AND lead_source_group = 'partnership'
        AND (payment_form IS NULL OR payment_form != 'Постоплата 50%')
        AND created_by != 14670647
        AND responsible_user_id != 14670647
),

agg AS (
    SELECT
        partner_name,
        created_date,
        created_month,

        COUNT(*) AS leads,

        -- Новые лиды
        SUM(CASE WHEN stage_id = 100124127 THEN 1 ELSE 0 END) AS new_leads,

        -- Сегменты
        SUM(CASE WHEN segment LIKE 'A%' THEN 1 ELSE 0 END) AS kval_a,
        SUM(CASE WHEN segment LIKE 'B%' THEN 1 ELSE 0 END) AS kval_b,
        SUM(CASE WHEN segment LIKE 'C%' THEN 1 ELSE 0 END) AS kval_c,
        SUM(CASE WHEN segment LIKE 'D%' THEN 1 ELSE 0 END) AS kval_d,
        SUM(CASE WHEN segment LIKE 'E%' THEN 1 ELSE 0 END) AS kval_e,

        -- Квалифицированные (A+B+C)
        SUM(
            CASE
                WHEN segment LIKE 'A%'
                  OR segment LIKE 'B%'
                  OR segment LIKE 'C%'
                THEN 1 ELSE 0
            END
        ) AS qualified_leads,

        -- Трэш (D+E)
        SUM(
            CASE
                WHEN segment LIKE 'D%'
                  OR segment LIKE 'E%'
                THEN 1 ELSE 0
            END
        ) AS trash_leads,

        -- Недозвоны
        SUM(CASE WHEN stage_id = 100124131 THEN 1 ELSE 0 END) AS nedozvony,

        -- Ждут оплату
        SUM(CASE WHEN stage_id = 100129031 THEN 1 ELSE 0 END) AS wait_for_payment,

        -- Оплаченные
        SUM(CASE WHEN stage_id = 100129035 THEN 1 ELSE 0 END) AS paid_deals,

        -- Выручка
        SUM(CASE WHEN stage_id = 100129035 THEN price ELSE 0 END) AS revenue

    FROM base
    GROUP BY
        partner_name,
        created_date,
        created_month
)

SELECT *
FROM agg