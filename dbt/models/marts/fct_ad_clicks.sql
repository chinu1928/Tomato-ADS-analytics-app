SELECT
    c.click_id,
    c.campaign_id,
    c.restaurant_id,
    r.city,
    c.customer_id,
    c.click_ts,
    c.click_date,
    DATE_TRUNC('week', c.click_date)::DATE AS week_start_date,
    c.platform,
    c.cost_inr
FROM {{ ref('stg_ad_clicks') }} c
LEFT JOIN {{ ref('stg_restaurants') }} r
    ON c.restaurant_id = r.restaurant_id
