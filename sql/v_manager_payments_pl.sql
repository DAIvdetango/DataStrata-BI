-- VIEW: v_manager_payments_pl
SELECT

    deal_owner AS manager,

    DATE(payment_date) AS report_date,

    COUNT(DISTINCT deal_id) AS deals_paid_pl,

    SUM(payment_amount_eur) AS revenue_pl

FROM `bi-analytics-251201.kommo_data.deals_paid`

WHERE payment_date IS NOT NULL

GROUP BY
    manager,
    report_date