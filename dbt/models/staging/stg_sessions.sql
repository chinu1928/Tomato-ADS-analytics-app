SELECT
    CASE TRIM(city)
        WHEN 'Bangalore' THEN 'Bengaluru'
        WHEN 'Bombay' THEN 'Mumbai'
        WHEN 'Calcutta' THEN 'Kolkata'
        WHEN 'New Delhi' THEN 'Delhi'
        ELSE TRIM(city)
    END AS city,
    CAST(date AS DATE) AS date,
    LOWER(TRIM(platform)) AS platform,
    TRIM(app_version) AS app_version,
    CAST(sessions AS BIGINT) AS sessions
FROM read_csv_auto('../data/sessions.csv', header=true)
