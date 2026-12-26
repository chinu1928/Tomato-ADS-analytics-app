-- Q15: How many distinct customers clicked an ad and then ordered from that restaurant?
-- Definition: Distinct non-null customer_id who clicked a Boost ad and placed a delivered order at that same restaurant within 24h (and anytime post-click).
SELECT
    COUNT(DISTINCT CASE WHEN is_delivered AND is_ad_attributed_24h THEN customer_id END) AS distinct_customers_24h_delivered,
    (
        SELECT COUNT(DISTINCT o.customer_id)
        FROM main.fct_orders o
        JOIN main.fct_ad_clicks c
          ON o.customer_id IS NOT NULL
         AND o.customer_id = c.customer_id
         AND o.restaurant_id = c.restaurant_id
         AND c.click_ts < o.order_ts
        WHERE o.is_delivered
    ) AS distinct_customers_anytime_delivered
FROM main.fct_orders;
