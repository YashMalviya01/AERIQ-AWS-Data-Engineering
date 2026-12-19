WITH observations AS (
    SELECT
        CAST(observed_at AS DATE)
            AS observation_date
    FROM {silver}.aircraft_positions

    UNION ALL

    SELECT CAST(snapshot_at AS DATE)
    FROM {silver}.aircraft_positions

    UNION ALL

    SELECT CAST(observed_at AS DATE)
    FROM {silver}.aircraft_trajectories

    UNION ALL

    SELECT CAST(observed_at AS DATE)
    FROM {silver}.flight_routes

    UNION ALL

    SELECT CAST(snapshot_at AS DATE)
    FROM {silver}.network_statistics
),

bounds AS (
    SELECT
        MIN(observation_date) AS start_date,

        MAX(observation_date) AS end_date

    FROM observations
),

calendar AS (
    SELECT CAST(calendar_date AS DATE) AS calendar_date

    FROM bounds

    CROSS JOIN UNNEST(
        sequence(
            start_date,
            end_date,
            INTERVAL '1' DAY
        )
    ) AS t(calendar_date)
)

SELECT
    CAST(date_format(CAST(calendar_date AS TIMESTAMP), '%Y%m%d') AS INTEGER)
        AS date_key,

    calendar_date,

    year(calendar_date) AS calendar_year,

    quarter(calendar_date) AS calendar_quarter,

    month(calendar_date) AS calendar_month,

    day(calendar_date) AS day_of_month,

    day_of_week(calendar_date) AS day_of_week,

    week(calendar_date) AS week_of_year,

    date_format(
        CAST(calendar_date AS TIMESTAMP),
        '%M'
    ) AS month_name,

    date_format(
        CAST(calendar_date AS TIMESTAMP),
        '%W'
    ) AS day_name,

    day_of_week(calendar_date) IN (6, 7)
        AS is_weekend

FROM calendar
