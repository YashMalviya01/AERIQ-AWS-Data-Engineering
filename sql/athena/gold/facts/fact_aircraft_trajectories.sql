SELECT
    trajectory_point_id AS trajectory_key,

    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(icao24 AS VARCHAR), 'UNKNOWN')))))) AS aircraft_key,

    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(COALESCE(aircraft_type, 'UNKNOWN') AS VARCHAR), 'UNKNOWN')))))) AS aircraft_type_key,

    CAST(date_format(observed_at, '%Y%m%d') AS INTEGER) AS date_key,

    CAST(hour(observed_at) * 100 + minute(observed_at) AS INTEGER) AS time_key,

    icao24,
    registration,
    aircraft_type,
    observed_at,
    latitude,
    longitude,
    altitude_ft,
    geometric_altitude_ft,
    ground_speed_knots,
    indicated_airspeed_knots,
    track_degrees,
    vertical_rate_fpm,
    geometric_vertical_rate_fpm,
    roll_degrees,
    on_ground,
    offset_seconds,
    trace_flags,
    source_type,
    provider,
    source_file,
    run_id,
    ingested_at

FROM {silver}.aircraft_trajectories
