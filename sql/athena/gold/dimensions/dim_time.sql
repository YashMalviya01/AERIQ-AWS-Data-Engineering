SELECT
    CAST(h * 100 + m AS INTEGER) AS time_key,

    h AS hour_of_day,

    m AS minute_of_hour,

    h * 60 + m AS minute_of_day,

    CONCAT(
        LPAD(CAST(h AS VARCHAR), 2, '0'),
        ':',
        LPAD(CAST(m AS VARCHAR), 2, '0')
    ) AS time_label,

    CASE
        WHEN h < 6 THEN 'night'
        WHEN h < 12 THEN 'morning'
        WHEN h < 18 THEN 'afternoon'
        ELSE 'evening'
    END AS day_period,

    'UTC' AS timezone

FROM UNNEST(sequence(0, 23)) AS hours(h)

CROSS JOIN UNNEST(sequence(0, 59)) AS minutes(m)
