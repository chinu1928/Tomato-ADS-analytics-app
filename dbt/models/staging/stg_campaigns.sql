SELECT
    campaign_id,
    restaurant_id,
    CAST(start_date AS DATE) AS start_date,
    CAST(end_date AS DATE) AS end_date,
    CAST(cpc_bid_inr AS DOUBLE) AS cpc_bid_inr,
    CAST(daily_budget_inr AS DOUBLE) AS daily_budget_inr,
    LOWER(TRIM(objective)) AS objective
FROM read_csv_auto('../data/campaigns.csv', header=true)
