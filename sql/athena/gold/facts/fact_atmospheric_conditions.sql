SELECT
    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(observation_id AS VARCHAR), 'UNKNOWN'), COALESCE(CAST(region_id AS VARCHAR), 'UNKNOWN'))))))
        AS atmosphere_key,

    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(icao24 AS VARCHAR), 'UNKNOWN')))))) AS aircraft_key,

    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(region_id AS VARCHAR), 'UNKNOWN')))))) AS region_key,

    CAST(date_format(observed_at, '%Y%m%d') AS INTEGER) AS date_key,

    CAST(hour(observed_at) * 100 + minute(observed_at) AS INTEGER) AS time_key,

    observation_id,
    icao24,
    region_id,
    observed_at,
    latitude,
    longitude,
    altitude_ft,

    CASE
        WHEN is_finite(wind_direction)
            AND wind_direction BETWEEN 0 AND 360
        THEN wind_direction
    END AS wind_direction,

    CASE
        WHEN is_finite(wind_speed_knots)
            AND wind_speed_knots >= 0
        THEN wind_speed_knots
    END AS wind_speed_knots,

    CASE
        WHEN is_finite(outside_air_temperature)
        THEN outside_air_temperature
    END AS outside_air_temperature,

    CASE
        WHEN is_finite(total_air_temperature)
        THEN total_air_temperature
    END AS total_air_temperature,

    provider,
    source_file,
    run_id

FROM {silver}.aircraft_positions

WHERE entity_type = 'aircraft'

    AND (
        (
            is_finite(wind_direction)
            AND wind_direction BETWEEN 0 AND 360
        )
        OR (
            is_finite(wind_speed_knots)
            AND wind_speed_knots >= 0
        )
        OR is_finite(outside_air_temperature)
        OR is_finite(total_air_temperature)
    )
