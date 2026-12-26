SELECT
    restaurant_id,
    restaurant_name,
    city,
    cuisine,
    rating,
    avg_item_price_inr,
    onboarded_date
FROM {{ ref('stg_restaurants') }}
