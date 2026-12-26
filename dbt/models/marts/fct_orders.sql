WITH candidate_clicks AS (
    SELECT
        o.order_id,
        c.click_id,
        c.campaign_id,
        c.click_ts,
        ROW_NUMBER() OVER (
            PARTITION BY o.order_id
            ORDER BY c.click_ts DESC, c.click_id DESC
        ) AS click_rank
    FROM {{ ref('stg_orders') }} o
    INNER JOIN {{ ref('stg_ad_clicks') }} c
        ON o.customer_id IS NOT NULL
        AND o.customer_id = c.customer_id
        AND o.restaurant_id = c.restaurant_id
        AND c.click_ts < o.order_ts
        AND o.order_ts <= c.click_ts + INTERVAL '24 hours'
)
SELECT
    o.order_id,
    o.restaurant_id,
    o.customer_id,
    o.city,
    o.order_ts,
    o.order_date,
    DATE_TRUNC('week', o.order_date)::DATE AS week_start_date,
    o.platform,
    o.app_version,
    o.payment_method,
    o.items_value_inr,
    o.delivery_fee_inr,
    o.discount_inr,
    o.net_order_value_inr,
    o.status,
    o.is_delivered,
    (cc.click_id IS NOT NULL) AS is_ad_attributed_24h,
    cc.click_id AS attributed_click_id,
    cc.campaign_id AS attributed_campaign_id,
    cc.click_ts AS attributed_click_ts
FROM {{ ref('stg_orders') }} o
LEFT JOIN candidate_clicks cc
    ON o.order_id = cc.order_id
    AND cc.click_rank = 1
