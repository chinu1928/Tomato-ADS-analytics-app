-- Q1: What was total GMV over the six months?
-- Definition: Sum of items_value_inr across all deduplicated delivered orders (2026-04-06 to 2026-10-04).
SELECT ROUND(SUM(items_value_inr), 2) AS total_gmv_inr FROM main.fct_orders WHERE is_delivered;
