-- VIEW: deals_segments_dashboard
SELECT 
    deal_id,
    deal_title,
    pipeline_id,
    pipeline_name,
    stage_id,
    stage_name,
    segment,
    price,
    responsible_user_id,
    responsible_user_name,
    created_at,
    DATE(created_at) AS created_date,
    closed_at,
    utm_source,
    lead_source_group,
    payment_form,
    loss_reason_name
FROM `bi-analytics-251201.kommo_data.fact_deals`
WHERE
    -- Только активные
    is_deleted = FALSE

    -- Нужная воронка
    AND pipeline_id = 12984871

    -- Валидный сегмент
    AND segment IS NOT NULL
    AND TRIM(segment) != ''
    AND segment != '0'

    -- Исключаем только дубль
    AND (loss_reason_id IS NULL OR loss_reason_id != 34654399)

    -- НЕ existing и НЕ referral_program
    AND (lead_source_group IS NULL 
         OR lead_source_group NOT IN ('existing', 'referral_program'))

    -- НЕ постоплата
    AND (payment_form IS NULL OR payment_form != 'Постоплата 50%')