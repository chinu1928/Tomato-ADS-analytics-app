SELECT
    restaurant_id,
    TRIM(name) AS restaurant_name,
    CASE TRIM(city)
        WHEN 'Bangalore' THEN 'Bengaluru'
        WHEN 'Bombay' THEN 'Mumbai'
        WHEN 'Calcutta' THEN 'Kolkata'
        WHEN 'New Delhi' THEN 'Delhi'
        ELSE TRIM(city)
    END AS city,
    TRIM(cuisine) AS cuisine,
    CAST(rating AS DOUBLE) AS rating,
    CAST(avg_item_price AS DOUBLE) AS avg_item_price_inr,
    CAST(onboarded_at AS DATE) AS onboarded_date
FROM read_csv_auto('../data/restaurants.csv', header=true)
