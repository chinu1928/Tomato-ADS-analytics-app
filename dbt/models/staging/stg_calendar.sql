SELECT
    CAST(date AS DATE) AS date,
    CASE TRIM(city)
        WHEN 'Bangalore' THEN 'Bengaluru'
        WHEN 'Bombay' THEN 'Mumbai'
        WHEN 'Calcutta' THEN 'Kolkata'
        WHEN 'New Delhi' THEN 'Delhi'
        ELSE TRIM(city)
    END AS city,
    CAST(rain_mm AS DOUBLE) AS rain_mm,
    CAST(is_festival AS BOOLEAN) AS is_festival,
    NULLIF(TRIM(festival_name), '') AS festival_name
FROM read_csv_auto('../data/calendar.csv', header=true)
