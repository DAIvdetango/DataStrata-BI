-- VIEW: v_sales_kpi
WITH deals_base AS (

SELECT
deal_id,
created_at

FROM `bi-analytics-251201.kommo_data.fact_deals`

WHERE
pipeline_id = 12984871
AND (payment_form IS NULL OR payment_form != 'Постоплата 50%')
AND created_by != 14670647
AND responsible_user_id != 14670647

),

stage_flags AS (

SELECT
deal_id,

MAX(IF(stage_after_name = 'Лид распределен',1,0)) AS distributed,
MAX(IF(stage_after_name = 'Консультация проведена',1,0)) AS consulted,
MAX(IF(stage_after_name = 'Предоплата получена',1,0)) AS prepaid,
MAX(IF(stage_after_name = 'Успешно реализовано',1,0)) AS won,
MAX(IF(stage_after_name = 'Закрыто и не реализовано',1,0)) AS lost

FROM `bi-analytics-251201.kommo_data.stage_history`

GROUP BY deal_id

)

SELECT

d.created_at,

COUNT(*) AS total_leads,

SUM(distributed) AS distributed_leads,
SUM(consulted) AS consultations,
SUM(prepaid) AS prepayments,
SUM(won) AS closed_won,
SUM(lost) AS closed_lost

FROM deals_base d
LEFT JOIN stage_flags s
ON d.deal_id = s.deal_id

GROUP BY d.created_at