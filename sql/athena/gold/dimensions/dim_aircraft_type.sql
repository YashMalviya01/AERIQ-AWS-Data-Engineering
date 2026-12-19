WITH combined AS (
    SELECT aircraft_type
    FROM {silver}.aircraft_positions

    UNION ALL

    SELECT aircraft_type
    FROM {silver}.aircraft_trajectories

    UNION ALL

    SELECT aircraft_type
    FROM {silver}.flight_routes

    UNION ALL

    SELECT 'UNKNOWN' AS aircraft_type
),

types AS (
    SELECT DISTINCT
        COALESCE(
            aircraft_type,
            'UNKNOWN'
        ) AS aircraft_type
    FROM combined
),

descriptions AS (
    SELECT
        aircraft_type,

        MAX(aircraft_description)
            AS aircraft_description

    FROM {silver}.aircraft_trajectories

    WHERE aircraft_type IS NOT NULL

    GROUP BY aircraft_type
)

SELECT
    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(t.aircraft_type AS VARCHAR), 'UNKNOWN')))))) AS aircraft_type_key,

    t.aircraft_type,

    d.aircraft_description,

    CASE
        WHEN t.aircraft_type IN ('GND', 'EMER')
            THEN 'ground_vehicle'

        WHEN t.aircraft_type IN (
            'UNKNOWN', 'UNKN', 'ZZZZ'
        )
            THEN 'unknown'

        ELSE 'aircraft'

    END AS type_category

FROM types AS t

LEFT JOIN descriptions AS d
    ON t.aircraft_type = d.aircraft_type
