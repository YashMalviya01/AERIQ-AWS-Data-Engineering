SELECT
    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(observation_id AS VARCHAR), 'UNKNOWN'), COALESCE(CAST(region_id AS VARCHAR), 'UNKNOWN'))))))
        AS position_key,

    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(icao24 AS VARCHAR), 'UNKNOWN')))))) AS aircraft_key,

    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(COALESCE(aircraft_type, 'UNKNOWN') AS VARCHAR), 'UNKNOWN')))))) AS aircraft_type_key,

    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(region_id AS VARCHAR), 'UNKNOWN')))))) AS region_key,

    CAST(date_format(observed_at, '%Y%m%d') AS INTEGER) AS date_key,

    CAST(hour(observed_at) * 100 + minute(observed_at) AS INTEGER) AS time_key,

    observation_id,
    icao24,
    region_id,
    callsign,
    registration,
    aircraft_type,
    entity_type,
    source_type,
    observed_at,
    snapshot_at,
    latitude,
    longitude,
    altitude_ft,
    geometric_altitude_ft,
    on_ground,
    ground_speed_knots,
    indicated_airspeed_knots,
    true_airspeed_knots,
    mach,
    track_degrees,
    vertical_rate_fpm,
    geometric_vertical_rate_fpm,
    squawk,
    emergency,
    position_age_seconds,
    message_age_seconds,
    message_count,
    rssi,
    distance_from_region_nm,
    bearing_from_region,
    provider,
    source_file,
    run_id,
    ingested_at

FROM {silver}.aircraft_positions
