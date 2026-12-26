-- Q2: How many restaurants ran Boost at least once?
-- Definition: Distinct restaurants with at least one active campaign-day having impressions > 0 within [start_date, end_date].
SELECT COUNT(DISTINCT d.restaurant_id) AS restaurants_ran_boost
FROM main.fct_ad_delivery d
JOIN main.dim_campaign c USING (campaign_id)
WHERE d.impressions > 0
  AND d.date >= c.start_date
  AND (c.end_date IS NULL OR d.date <= c.end_date);
