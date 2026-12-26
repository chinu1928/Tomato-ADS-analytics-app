-- Q12: Which restaurant spent the most on Boost, and how much?
-- Definition: Top restaurant by total valid in-flight ad spend (SUM(spend_inr) in fct_ad_delivery).
SELECT
    d.restaurant_id,
    r.restaurant_name,
    r.city,
    r.cuisine,
    ROUND(SUM(d.spend_inr), 2) AS total_spend_inr
FROM main.fct_ad_delivery d
JOIN main.dim_restaurant r USING (restaurant_id)
GROUP BY 1, 2, 3, 4
ORDER BY total_spend_inr DESC
LIMIT 1;
