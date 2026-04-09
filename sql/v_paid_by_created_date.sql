-- VIEW: v_paid_by_created_date
SELECT
    DATE(d.created_at) AS created_date,
    DATE_TRUNC(DATE(d.created_at), MONTH) AS created_month,
    d.lead_source_group AS source,

    COUNT(DISTINCT d.deal_id) AS total_deals,

    COUNT(DISTINCT CASE 
        WHEN p.deal_id IS NOT NULL THEN d.deal_id 
    END) AS paid_deals,

    SUM(IFNULL(p.payment_amount_eur, 0)) AS payment_amount

FROM `bi-analytics-251201.kommo_data.fact_deals` d

LEFT JOIN `bi-analytics-251201.kommo_data.deals_paid` p
    ON p.deal_id = d.deal_id

WHERE
    d.is_deleted = FALSE
    AND d.pipeline_id = 12984871
    AND IFNULL(d.lead_source_group, '')
        NOT IN ('existing', 'referral_program')
    AND (d.payment_form IS NULL 
         OR d.payment_form != 'Постоплата 50%')

GROUP BY
    created_date,
    created_month,
    source