-- Q7: Which city has the highest CTR?
-- Definition: City with highest viewable CTR (total valid clicks divided by total viewable impressions).
SELECT
    city,
    ROUND(SUM(clicks) * 100.0 / NULLIF(SUM(viewable_impressions), 0), 4) AS viewable_ctr_pct,
    ROUND(SUM(clicks) * 100.0 / NULLIF(SUM(impressions), 0), 4) AS served_ctr_pct
FROM main.fct_ad_delivery
GROUP BY city
ORDER BY viewable_ctr_pct DESC;
