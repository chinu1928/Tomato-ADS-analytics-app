SELECT campaign_id, date, impressions, viewable_impressions
FROM {{ ref('fct_ad_delivery') }}
WHERE viewable_impressions > impressions OR impressions < 0 OR viewable_impressions < 0
