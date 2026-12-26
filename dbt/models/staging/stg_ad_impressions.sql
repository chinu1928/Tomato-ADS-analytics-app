SELECT
    campaign_id,
    CAST(date AS DATE) AS date,
    CAST(impressions AS BIGINT) AS impressions,
    CAST(viewable_impressions AS BIGINT) AS viewable_impressions
FROM read_csv_auto('../data/ad_impressions.csv', header=true)
