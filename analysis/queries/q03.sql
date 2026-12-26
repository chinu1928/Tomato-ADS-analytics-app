-- Q3: What is the overall CTR of Boost?
-- Definition: Total valid in-flight clicks divided by total viewable impressions (with served-impression CTR also shown).
SELECT
    ROUND(SUM(clicks) * 100.0 / NULLIF(SUM(viewable_impressions), 0), 4) AS viewable_ctr_pct,
    ROUND(SUM(clicks) * 100.0 / NULLIF(SUM(impressions), 0), 4) AS served_ctr_pct,
    SUM(clicks) AS total_clicks,
    SUM(viewable_impressions) AS total_viewable_impressions
FROM main.fct_ad_delivery;
