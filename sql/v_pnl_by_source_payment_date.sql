-- VIEW: v_pnl_by_source_payment_date
SELECT
    DATE(p.payment_date) AS payment_date,
    d.pipeline_id,
    d.lead_source_group AS lead_source,

    -- ВСЕ оплаты в выбранный период
    COUNT(DISTINCT p.deal_id) AS all_paid_deals,
    SUM(p.payment_amount_eur) AS all_payment_amount,

    -- P&L (созданы раньше даты оплаты)
    COUNT(DISTINCT CASE
        WHEN DATE(d.created_at) < DATE(p.payment_date)
        THEN p.deal_id
    END) AS pnl_paid_deals,

    SUM(CASE
        WHEN DATE(d.created_at) < DATE(p.payment_date)
        THEN p.payment_amount_eur
        ELSE 0
    END) AS pnl_payment_amount,

    -- Когортные (созданы в день оплаты ИЛИ позже)
    COUNT(DISTINCT CASE
        WHEN DATE(d.created_at) >= DATE(p.payment_date)
        THEN p.deal_id
    END) AS cohort_paid_deals,

    SUM(CASE
        WHEN DATE(d.created_at) >= DATE(p.payment_date)
        THEN p.payment_amount_eur
        ELSE 0
    END) AS cohort_payment_amount

FROM `bi-analytics-251201.kommo_data.deals_paid` p
JOIN `bi-analytics-251201.kommo_data.fact_deals` d
    ON d.deal_id = p.deal_id

WHERE
    d.is_deleted = FALSE
    AND d.pipeline_id = 12984871
    AND (d.payment_form IS NULL 
         OR d.payment_form != 'Постоплата 50%')

GROUP BY
    payment_date,
    d.pipeline_id,
    lead_source