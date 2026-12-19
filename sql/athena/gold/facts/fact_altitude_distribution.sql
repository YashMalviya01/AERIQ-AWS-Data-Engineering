WITH classified AS (
    SELECT
        region_id,
        snapshot_epoch,
        snapshot_at,
        icao24,

        CASE
            WHEN on_ground = TRUE
                THEN 'ground'

            WHEN altitude_ft IS NULL
                OR NOT is_finite(altitude_ft)
                THEN 'unknown'

            WHEN altitude_ft < 10000
                THEN 'below_10000'

            WHEN altitude_ft < 20000
                THEN '10000_19999'

            WHEN altitude_ft < 30000
                THEN '20000_29999'

            WHEN altitude_ft < 40000
                THEN '30000_39999'

            ELSE '40000_plus'

        END AS altitude_band

    FROM {silver}.aircraft_positions

    WHERE entity_type = 'aircraft'
)

SELECT
    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(region_id AS VARCHAR), 'UNKNOWN'), COALESCE(CAST(snapshot_epoch AS VARCHAR), 'UNKNOWN'), COALESCE(CAST(altitude_band AS VARCHAR), 'UNKNOWN')))))) AS altitude_distribution_key,

    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(region_id AS VARCHAR), 'UNKNOWN')))))) AS region_key,

    CAST(date_format(snapshot_at, '%Y%m%d') AS INTEGER) AS date_key,

    CAST(hour(snapshot_at) * 100 + minute(snapshot_at) AS INTEGER) AS time_key,

    region_id,
    snapshot_epoch,
    snapshot_at,
    altitude_band,

    COUNT(*) AS observation_count,

    COUNT(DISTINCT icao24) AS unique_aircraft

FROM classified

GROUP BY
    region_id,
    snapshot_epoch,
    snapshot_at,
    altitude_band
