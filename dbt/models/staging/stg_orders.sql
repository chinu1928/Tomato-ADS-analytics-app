WITH ranked_orders AS (
    SELECT
        order_id,
        restaurant_id,
        customer_id,
        CASE TRIM(city)
            WHEN 'Bangalore' THEN 'Bengaluru'
            WHEN 'Bombay' THEN 'Mumbai'
            WHEN 'Calcutta' THEN 'Kolkata'
            WHEN 'New Delhi' THEN 'Delhi'
            ELSE TRIM(city)
        END AS city,
        CAST(order_ts AS TIMESTAMP) AS order_ts,
        CAST(order_ts AS DATE) AS order_date,
        LOWER(TRIM(platform)) AS platform,
        TRIM(app_version) AS app_version,
        LOWER(TRIM(payment_method)) AS payment_method,
        CAST(items_value_inr AS DOUBLE) AS items_value_inr,
        CAST(delivery_fee_inr AS DOUBLE) AS delivery_fee_inr,
        CAST(discount_inr AS DOUBLE) AS discount_inr,
        LOWER(TRIM(status)) AS status,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY (customer_id IS NOT NULL) DESC, CAST(order_ts AS TIMESTAMP) DESC
        ) AS rn
    FROM read_csv_auto('../data/orders.csv', header=true)
)
SELECT
    order_id,
    restaurant_id,
    customer_id,
    city,
    order_ts,
    order_date,
    platform,
    app_version,
    payment_method,
    items_value_inr,
    delivery_fee_inr,
    discount_inr,
    (items_value_inr + delivery_fee_inr - discount_inr) AS net_order_value_inr,
    (status = 'delivered') AS is_delivered,
    status
FROM ranked_orders
WHERE rn = 1
