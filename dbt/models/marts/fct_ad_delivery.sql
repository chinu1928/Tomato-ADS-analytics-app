WITH click_daily AS (
    SELECT
        campaign_id,
        click_date AS date,
        COUNT(*) AS clicks,
        ROUND(SUM(cost_inr), 4) AS spend_inr
    FROM {{ ref('stg_ad_clicks') }}
    GROUP BY 1, 2
),
all_keys AS (
    SELECT campaign_id, date FROM {{ ref('stg_ad_impressions') }}
    UNION
    SELECT campaign_id, date FROM click_daily
)
SELECT
    k.campaign_id,
    camp.restaurant_id,
    r.city,
    k.date,
    DATE_TRUNC('week', k.date)::DATE AS week_start_date,
    COALESCE(i.impressions, 0) AS impressions,
    COALESCE(i.viewable_impressions, 0) AS viewable_impressions,
    COALESCE(cd.clicks, 0) AS clicks,
    COALESCE(cd.spend_inr, 0.0) AS spend_inr,
    camp.daily_budget_inr,
    LEAST(COALESCE(cd.spend_inr, 0.0), camp.daily_budget_inr) AS capped_spend_inr,
    (COALESCE(cd.spend_inr, 0.0) > camp.daily_budget_inr) AS is_over_daily_budget
FROM all_keys k
LEFT JOIN {{ ref('stg_ad_impressions') }} i
    ON k.campaign_id = i.campaign_id AND k.date = i.date
LEFT JOIN click_daily cd
    ON k.campaign_id = cd.campaign_id AND k.date = cd.date
LEFT JOIN {{ ref('stg_campaigns') }} camp
    ON k.campaign_id = camp.campaign_id
LEFT JOIN {{ ref('stg_restaurants') }} r
    ON camp.restaurant_id = r.restaurant_id
