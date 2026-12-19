SELECT
    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(region_id AS VARCHAR), 'UNKNOWN'), COALESCE(CAST(snapshot_epoch AS VARCHAR), 'UNKNOWN'))))))
        AS traffic_key,

    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(region_id AS VARCHAR), 'UNKNOWN')))))) AS region_key,

    CAST(date_format(snapshot_at, '%Y%m%d') AS INTEGER) AS date_key,

    CAST(hour(snapshot_at) * 100 + minute(snapshot_at) AS INTEGER) AS time_key,

    region_id,
    snapshot_epoch,
    snapshot_at,

    COUNT(*) AS total_observations,

    COUNT(DISTINCT icao24) AS unique_entities,

    COUNT(DISTINCT CASE
        WHEN entity_type = 'aircraft'
        THEN icao24
    END) AS unique_aircraft,

    COUNT_IF(entity_type = 'aircraft')
        AS aircraft_observations,

    COUNT_IF(
        entity_type = 'aircraft'
        AND on_ground = FALSE
    ) AS airborne_observations,

    COUNT_IF(
        entity_type = 'aircraft'
        AND on_ground = TRUE
    ) AS ground_aircraft_observations,

    COUNT_IF(entity_type = 'ground_vehicle')
        AS ground_vehicle_observations,

    COUNT_IF(entity_type = 'ground_obstacle')
        AS ground_obstacle_observations,

    COUNT_IF(entity_type = 'unknown')
        AS unknown_entity_observations,

    AVG(altitude_ft) FILTER (
        WHERE entity_type = 'aircraft'
            AND on_ground = FALSE
            AND is_finite(altitude_ft)
    ) AS avg_airborne_altitude_ft,

    AVG(ground_speed_knots) FILTER (
        WHERE entity_type = 'aircraft'
            AND is_finite(ground_speed_knots)
    ) AS avg_ground_speed_knots

FROM {silver}.aircraft_positions

GROUP BY
    region_id,
    snapshot_epoch,
    snapshot_at
