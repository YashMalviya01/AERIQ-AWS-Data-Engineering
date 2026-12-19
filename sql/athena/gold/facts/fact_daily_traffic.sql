SELECT
    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(CAST(snapshot_at AS DATE) AS VARCHAR), 'UNKNOWN'), COALESCE(CAST(region_id AS VARCHAR), 'UNKNOWN'))))))
        AS daily_traffic_key,

    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(region_id AS VARCHAR), 'UNKNOWN')))))) AS region_key,

    CAST(date_format(snapshot_at, '%Y%m%d') AS INTEGER) AS date_key,

    CAST(snapshot_at AS DATE) AS traffic_date,

    region_id,

    COUNT(DISTINCT snapshot_epoch)
        AS snapshots_collected,

    COUNT(*) AS total_observations,

    COUNT_IF(entity_type = 'aircraft')
        AS aircraft_observations,

    COUNT(DISTINCT CASE
        WHEN entity_type = 'aircraft'
        THEN icao24
    END) AS unique_aircraft_observed,

    COUNT_IF(
        entity_type = 'aircraft'
        AND on_ground = FALSE
    ) AS airborne_observations,

    COUNT_IF(
        entity_type = 'aircraft'
        AND on_ground = TRUE
    ) AS ground_aircraft_observations,

    MIN(snapshot_at) AS first_snapshot_at,

    MAX(snapshot_at) AS last_snapshot_at,

    'sampled_regional_traffic' AS measurement_scope

FROM {silver}.aircraft_positions

GROUP BY
    CAST(snapshot_at AS DATE),
    CAST(date_format(snapshot_at, '%Y%m%d') AS INTEGER),
    region_id
