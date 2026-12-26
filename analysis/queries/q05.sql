-- Q5: What was total ad spend?
-- Definition: Sum of cost_inr across all valid in-flight clicks (excluding 368 pre-campaign-start clicks).
SELECT ROUND(SUM(spend_inr), 2) AS total_ad_spend_inr FROM main.fct_ad_delivery;
