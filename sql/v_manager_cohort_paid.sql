-- VIEW: v_manager_cohort_paid
SELECT

    TRIM(deal_owner) AS manager,

    DATE(add_time) AS report_date,

    COUNT(DISTINCT deal_id) AS paid_deals,

    SUM(payment_amount_eur) AS revenue

FROM `bi-analytics-251201.kommo_data.deals_paid`

WHERE
    payment_date IS NOT NULL
    AND DATE(payment_date) >= DATE(add_time)

GROUP BY
    manager,
    report_date