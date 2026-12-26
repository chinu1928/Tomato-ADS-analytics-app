-- Q4: What share of Boost clicks led to an order?
-- Definition: 24h last-click attributed delivered orders (same customer & restaurant) divided by total valid clicks.
WITH attr AS (
    SELECT COUNT(*) AS attr_orders FROM main.fct_orders WHERE is_delivered AND is_ad_attributed_24h
),
clk AS (
    SELECT COUNT(*) AS total_clicks FROM main.fct_ad_clicks
)
SELECT
    ROUND(attr.attr_orders * 100.0 / NULLIF(clk.total_clicks, 0), 4) AS click_to_order_pct,
    attr.attr_orders,
    clk.total_clicks
FROM attr CROSS JOIN clk;
