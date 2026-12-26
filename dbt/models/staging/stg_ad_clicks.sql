WITH raw_clicks AS (
    SELECT
        click_id,
        restaurant_id,
        customer_id,
        CAST(click_ts AS TIMESTAMP) AS click_ts,
        CAST(click_ts AS DATE) AS click_date,
        campaign_id,
        CAST(cost_inr AS DOUBLE) AS cost_inr,
        LOWER(TRIM(platform)) AS platform
    FROM read_csv_auto('../data/ad_clicks.csv', header=true)
),
with_campaign AS (
    SELECT
        c.*,
        camp.start_date AS campaign_start_date,
        camp.end_date AS campaign_end_date,
        (c.click_date < camp.start_date) AS is_before_campaign_start
    FROM raw_clicks c
    LEFT JOIN {{ ref('stg_campaigns') }} camp
        ON c.campaign_id = camp.campaign_id
)
SELECT
    click_id,
    restaurant_id,
    customer_id,
    click_ts,
    click_date,
    campaign_id,
    cost_inr,
    platform
FROM with_campaign
WHERE NOT is_before_campaign_start
