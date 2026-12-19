WITH classified AS (
    SELECT
        region_id,
        snapshot_epoch,
        snapshot_at,
        icao24,

        CASE
            WHEN ground_speed_knots IS NULL
                OR NOT is_finite(ground_speed_knots)
                OR ground_speed_knots < 0
                THEN 'unknown'

            WHEN ground_speed_knots < 100
                THEN 'below_100'

            WHEN ground_speed_knots < 250
                THEN '100_249'

            WHEN ground_speed_knots < 400
                THEN '250_399'

            WHEN ground_speed_knots < 500
                THEN '400_499'

            ELSE '500_plus'

        END AS speed_band

    FROM {silver}.aircraft_positions

    WHERE entity_type = 'aircraft'
)

SELECT
    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(region_id AS VARCHAR), 'UNKNOWN'), COALESCE(CAST(snapshot_epoch AS VARCHAR), 'UNKNOWN'), COALESCE(CAST(speed_band AS VARCHAR), 'UNKNOWN')))))) AS speed_distribution_key,

    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(region_id AS VARCHAR), 'UNKNOWN')))))) AS region_key,

    CAST(date_format(snapshot_at, '%Y%m%d') AS INTEGER) AS date_key,

    CAST(hour(snapshot_at) * 100 + minute(snapshot_at) AS INTEGER) AS time_key,

    region_id,
    snapshot_epoch,
    snapshot_at,
    speed_band,

    COUNT(*) AS observation_count,

    COUNT(DISTINCT icao24) AS unique_aircraft

FROM classified

GROUP BY
    region_id,
    snapshot_epoch,
    snapshot_at,
    speed_band
