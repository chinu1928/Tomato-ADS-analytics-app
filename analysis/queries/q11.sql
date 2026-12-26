-- Q11: What share of orders were cancelled, and what share failed at payment?
-- Definition: Share of all deduplicated order attempts (delivered + cancelled + payment_failed) by status.
SELECT
    COUNT(*) AS total_order_attempts,
    ROUND(SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 4) AS cancelled_pct,
    ROUND(SUM(CASE WHEN status = 'payment_failed' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 4) AS payment_failed_pct,
    ROUND(SUM(CASE WHEN status = 'delivered' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 4) AS delivered_pct
FROM main.fct_orders;
