SELECT
    date,
    city,
    DATE_TRUNC('week', date)::DATE AS week_start_date,
    EXTRACT('week' FROM date) AS iso_week_num,
    ((date - DATE '2026-04-06') // 7) + 1 AS dataset_week_num,
    DAYNAME(date) AS day_of_week,
    (EXTRACT('dow' FROM date) IN (0, 6)) AS is_weekend,
    rain_mm,
    (rain_mm > 0) AS is_rainy_day,
    is_festival,
    festival_name,
    CASE
        WHEN city IN ('Bengaluru', 'Hyderabad', 'Pune', 'Chennai') THEN DATE '2026-06-01'
        ELSE DATE '2026-07-27'
    END AS boost_launch_date,
    CASE
        WHEN city IN ('Bengaluru', 'Hyderabad', 'Pune', 'Chennai') THEN (date >= DATE '2026-06-01')
        ELSE (date >= DATE '2026-07-27')
    END AS is_boost_live
FROM {{ ref('stg_calendar') }}
