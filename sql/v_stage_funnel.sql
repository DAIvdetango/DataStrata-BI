-- VIEW: v_stage_funnel
SELECT
    stage_after_name AS stage_name,

    CASE
        WHEN stage_after_name = "Лид распределен" THEN 1
        WHEN stage_after_name = "Взят в работу" THEN 2
        WHEN stage_after_name = "Контакт установлен" THEN 3
        WHEN stage_after_name = "Консультация проведена" THEN 4
        WHEN stage_after_name = "Шаблон договора отправлен" THEN 5
        WHEN stage_after_name = "Счет выставлен" THEN 6
        WHEN stage_after_name = "Предоплата получена" THEN 7
    END AS stage_order,

    COUNT(DISTINCT deal_id) AS deals

FROM `bi-analytics-251201.kommo_data.stage_history`

WHERE

    pipeline_after_name = "Консультации (A, B, C)"

    AND stage_after_name IN (
        "Лид распределен",
        "Взят в работу",
        "Контакт установлен",
        "Консультация проведена",
        "Шаблон договора отправлен",
        "Счет выставлен",
        "Предоплата получена"
    )

GROUP BY stage_name, stage_order