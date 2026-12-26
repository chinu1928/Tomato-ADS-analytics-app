-- Q6: What is the ROAS of Boost the way sales measures it?
-- Definition: Sales reports ~3x ROAS: 24h last-click attributed delivered items GMV divided by total ad spend.
WITH spend AS (
    SELECT SUM(spend_inr) AS total_spend FROM main.fct_ad_delivery
),
attr AS (
    SELECT SUM(items_value_inr) AS attr_gmv FROM main.fct_orders WHERE is_delivered AND is_ad_attributed_24h
)
SELECT
    ROUND(attr.attr_gmv / NULLIF(spend.total_spend, 0), 4) AS sales_roas_24h,
    ROUND(attr.attr_gmv, 2) AS attributed_gmv_inr,
    ROUND(spend.total_spend, 2) AS total_ad_spend_inr
FROM attr CROSS JOIN spend;
