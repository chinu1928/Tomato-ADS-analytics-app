SELECT
    c.campaign_id,
    c.restaurant_id,
    r.city,
    r.cuisine,
    c.start_date,
    c.end_date,
    c.cpc_bid_inr,
    c.daily_budget_inr,
    c.objective
FROM {{ ref('stg_campaigns') }} c
LEFT JOIN {{ ref('stg_restaurants') }} r
    ON c.restaurant_id = r.restaurant_id
