{{ config(severity = 'warn') }}
SELECT campaign_id, date, spend_inr, daily_budget_inr
FROM {{ ref('fct_ad_delivery') }}
WHERE is_over_daily_budget
