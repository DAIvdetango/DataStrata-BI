-- VIEW: ad_costs_all
SELECT
    date,
    source,
    spend
FROM `bi-analytics-251201.kommo_data.ad_costs_google`

UNION ALL

SELECT
    date_start AS date,
    source,
    spend
FROM `bi-analytics-251201.kommo_data.ad_costs_meta`