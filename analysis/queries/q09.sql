-- Q9: After launch, is the average order value different at restaurants that ran Boost?
-- Definition: Post-launch (date >= city boost_launch_date) mean items_value_inr of delivered orders: Boost adopters vs non-Boost restaurants.
WITH boost_rest AS (
    SELECT DISTINCT d.restaurant_id
    FROM main.fct_ad_delivery d
    JOIN main.dim_campaign c USING (campaign_id)
    WHERE d.impressions > 0
      AND d.date >= c.start_date
      AND (c.end_date IS NULL OR d.date <= c.end_date)
)
SELECT
    CASE WHEN br.restaurant_id IS NOT NULL THEN 'Ran Boost' ELSE 'Did Not Run Boost' END AS cohort,
    COUNT(*) AS post_launch_delivered_orders,
    ROUND(AVG(o.items_value_inr), 2) AS avg_order_value_inr,
    ROUND(MEDIAN(o.items_value_inr), 2) AS median_order_value_inr
FROM main.fct_orders o
JOIN main.dim_city_day cd ON o.city = cd.city AND o.order_date = cd.date
LEFT JOIN boost_rest br ON o.restaurant_id = br.restaurant_id
WHERE o.is_delivered AND cd.is_boost_live
GROUP BY 1
ORDER BY 1 DESC;
