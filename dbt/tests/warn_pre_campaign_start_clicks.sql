{{ config(severity = 'warn') }}
SELECT c.click_id, c.campaign_id, CAST(c.click_ts AS DATE) AS click_date, camp.start_date
FROM read_csv_auto('../data/ad_clicks.csv', header=true) c
JOIN {{ ref('stg_campaigns') }} camp ON c.campaign_id = camp.campaign_id
WHERE CAST(c.click_ts AS DATE) < camp.start_date
