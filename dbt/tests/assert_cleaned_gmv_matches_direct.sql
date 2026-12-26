WITH direct_dedup AS (
    SELECT
        order_id, items_value_inr, delivery_fee_inr, discount_inr, LOWER(TRIM(status)) AS status,
        ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY (customer_id IS NOT NULL) DESC, CAST(order_ts AS TIMESTAMP) DESC) AS rn
    FROM read_csv_auto('../data/orders.csv', header=true)
),
direct_gmv AS (
    SELECT ROUND(SUM(items_value_inr), 2) AS d_items, ROUND(SUM(items_value_inr + delivery_fee_inr - discount_inr), 2) AS d_net, COUNT(*) AS d_cnt
    FROM direct_dedup WHERE rn = 1 AND status = 'delivered'
),
mart_gmv AS (
    SELECT ROUND(SUM(items_value_inr), 2) AS m_items, ROUND(SUM(net_order_value_inr), 2) AS m_net, COUNT(*) AS m_cnt
    FROM {{ ref('fct_orders') }} WHERE is_delivered
)
SELECT * FROM direct_gmv CROSS JOIN mart_gmv
WHERE ABS(d_items - m_items) > 0.01 OR ABS(d_net - m_net) > 0.01 OR d_cnt != m_cnt
