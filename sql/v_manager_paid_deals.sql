-- VIEW: v_manager_paid_deals
SELECT

    TRIM(deal_owner) AS manager,

    DATE(payment_date) AS report_date,

    COUNT(DISTINCT deal_id) AS paid_deals,

    SUM(payment_amount_eur) AS revenue_cash

FROM `bi-analytics-251201.kommo_data.deals_paid`

WHERE payment_date IS NOT NULL

GROUP BY
    manager,
    report_date