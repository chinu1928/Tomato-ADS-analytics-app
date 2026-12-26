-- Q8: Which cuisine converts clicks to orders best?
-- Definition: Cuisine with highest click-to-order conversion rate (24h attributed delivered orders divided by valid clicks).
WITH clk AS (
    SELECT r.cuisine, COUNT(*) AS clicks
    FROM main.fct_ad_clicks c
    JOIN main.dim_restaurant r USING (restaurant_id)
    GROUP BY 1
),
ord AS (
    SELECT r.cuisine, COUNT(*) AS attr_orders
    FROM main.fct_orders o
    JOIN main.dim_restaurant r USING (restaurant_id)
    WHERE o.is_delivered AND o.is_ad_attributed_24h
    GROUP BY 1
)
SELECT
    clk.cuisine,
    ROUND(COALESCE(ord.attr_orders, 0) * 100.0 / NULLIF(clk.clicks, 0), 4) AS conversion_rate_pct,
    COALESCE(ord.attr_orders, 0) AS attr_orders,
    clk.clicks
FROM clk
LEFT JOIN ord USING (cuisine)
ORDER BY conversion_rate_pct DESC;
