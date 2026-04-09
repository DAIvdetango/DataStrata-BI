-- VIEW: v_cpql_by_source
WITH leads AS (
    SELECT
        lead_source AS source,
        created_date AS date,
        SUM(leads) AS total_leads,
        SUM(qualified_leads) AS qualified_leads
    FROM `bi-analytics-251201.kommo_data.km_marketing_main`
    GROUP BY source, date
),

costs AS (
    SELECT
        source,
        date,
        SUM(spend) AS total_spend
    FROM `bi-analytics-251201.kommo_data.ad_costs_all`
    GROUP BY source, date
)

SELECT
    l.source,
    l.date,
    IFNULL(c.total_spend, 0) AS total_spend,
    l.total_leads,
    l.qualified_leads

FROM leads l
LEFT JOIN costs c
    ON l.source = c.source
    AND l.date = c.date