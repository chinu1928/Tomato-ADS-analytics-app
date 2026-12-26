SELECT
    city,
    date,
    DATE_TRUNC('week', date)::DATE AS week_start_date,
    platform,
    app_version,
    sessions
FROM {{ ref('stg_sessions') }}
