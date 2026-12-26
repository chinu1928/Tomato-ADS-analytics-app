-- Q10: Which week had the lowest GMV in Kolkata, and by how much did it fall?
-- Definition: Lowest Monday-Sunday week delivered GMV in Kolkata, compared against the prior week and weekly average.
WITH wk AS (
    SELECT
        cd.dataset_week_num,
        cd.week_start_date,
        ROUND(SUM(o.items_value_inr), 2) AS kolkata_gmv_inr
    FROM main.fct_orders o
    JOIN main.dim_city_day cd ON o.city = cd.city AND o.order_date = cd.date
    WHERE o.is_delivered AND o.city = 'Kolkata'
    GROUP BY 1, 2
),
with_lags AS (
    SELECT
        dataset_week_num,
        week_start_date,
        kolkata_gmv_inr,
        LAG(kolkata_gmv_inr) OVER (ORDER BY dataset_week_num) AS prev_week_gmv_inr,
        ROUND(AVG(kolkata_gmv_inr) OVER (), 2) AS avg_weekly_gmv_inr
    FROM wk
)
SELECT
    dataset_week_num,
    week_start_date,
    kolkata_gmv_inr,
    prev_week_gmv_inr,
    ROUND(kolkata_gmv_inr - prev_week_gmv_inr, 2) AS wow_change_inr,
    ROUND((kolkata_gmv_inr - prev_week_gmv_inr) * 100.0 / NULLIF(prev_week_gmv_inr, 0), 2) AS wow_change_pct,
    ROUND(kolkata_gmv_inr - avg_weekly_gmv_inr, 2) AS vs_avg_change_inr
FROM with_lags
ORDER BY kolkata_gmv_inr ASC
LIMIT 1;
