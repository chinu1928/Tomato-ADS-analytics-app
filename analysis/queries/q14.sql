-- Q14: How did all-India GMV change in week 21 compared with week 20?
-- Definition: Dataset calendar weeks (Week 1 starts Monday 2026-04-06; Week 20 = 2026-08-17, Week 21 = 2026-08-24) delivered items GMV across all 9 cities.
WITH wk AS (
    SELECT
        cd.dataset_week_num,
        ROUND(SUM(o.items_value_inr), 2) AS gmv_inr
    FROM main.fct_orders o
    JOIN main.dim_city_day cd ON o.city = cd.city AND o.order_date = cd.date
    WHERE o.is_delivered AND cd.dataset_week_num IN (20, 21)
    GROUP BY 1
)
SELECT
    MAX(CASE WHEN dataset_week_num = 20 THEN gmv_inr END) AS week_20_gmv_inr,
    MAX(CASE WHEN dataset_week_num = 21 THEN gmv_inr END) AS week_21_gmv_inr,
    ROUND(MAX(CASE WHEN dataset_week_num = 21 THEN gmv_inr END) - MAX(CASE WHEN dataset_week_num = 20 THEN gmv_inr END), 2) AS diff_inr,
    ROUND((MAX(CASE WHEN dataset_week_num = 21 THEN gmv_inr END) - MAX(CASE WHEN dataset_week_num = 20 THEN gmv_inr END)) * 100.0 / NULLIF(MAX(CASE WHEN dataset_week_num = 20 THEN gmv_inr END), 0), 4) AS pct_change
FROM wk;
