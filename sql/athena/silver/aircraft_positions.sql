WITH typed AS (
    SELECT
        LOWER(NULLIF(TRIM(hex), '')) AS icao24,
        UPPER(NULLIF(TRIM(flight), '')) AS callsign,
        UPPER(NULLIF(TRIM(r), '')) AS registration,
        UPPER(NULLIF(TRIM(t), '')) AS aircraft_type,
        NULLIF(TRIM(type), '') AS source_type,

        TRY_CAST(lat AS DOUBLE) AS latitude,
        TRY_CAST(lon AS DOUBLE) AS longitude,

        
        CASE
            WHEN regexp_like(
                TRIM(alt_baro),
                '^[+-]?[0-9]+([.][0-9]+)?$'
            )
            THEN TRY_CAST(alt_baro AS DOUBLE)
        END
     AS altitude_ft,
        TRY_CAST(alt_geom AS DOUBLE) AS geometric_altitude_ft,
        
        CASE
            WHEN LOWER(TRIM(alt_baro)) = 'ground'
                THEN TRUE
            WHEN 
        CASE
            WHEN regexp_like(
                TRIM(alt_baro),
                '^[+-]?[0-9]+([.][0-9]+)?$'
            )
            THEN TRY_CAST(alt_baro AS DOUBLE)
        END
     IS NOT NULL
                THEN FALSE
        END
     AS on_ground,

        TRY_CAST(gs AS DOUBLE) AS ground_speed_knots,
        TRY_CAST(ias AS DOUBLE) AS indicated_airspeed_knots,
        TRY_CAST(tas AS DOUBLE) AS true_airspeed_knots,
        TRY_CAST(mach AS DOUBLE) AS mach,
        TRY_CAST(track AS DOUBLE) AS track_degrees,

        TRY_CAST(baro_rate AS DOUBLE) AS vertical_rate_fpm,
        TRY_CAST(geom_rate AS DOUBLE) AS geometric_vertical_rate_fpm,

        TRY_CAST(wd AS DOUBLE) AS wind_direction,
        TRY_CAST(ws AS DOUBLE) AS wind_speed_knots,
        TRY_CAST(oat AS DOUBLE) AS outside_air_temperature,
        TRY_CAST(tat AS DOUBLE) AS total_air_temperature,

        NULLIF(TRIM(squawk), '') AS squawk,
        NULLIF(TRIM(emergency), '') AS emergency,
        UPPER(NULLIF(TRIM(category), '')) AS emitter_category,

        TRY_CAST(seen AS DOUBLE) AS message_age_seconds,
        TRY_CAST(seen_pos AS DOUBLE) AS position_age_seconds,

        TRY_CAST(messages AS BIGINT) AS message_count,
        TRY_CAST(rssi AS DOUBLE) AS rssi,

        TRY_CAST(nic AS BIGINT) AS nic,
        TRY_CAST(nac_p AS BIGINT) AS nac_p,
        TRY_CAST(nac_v AS BIGINT) AS nac_v,

        TRY_CAST(dst AS DOUBLE) AS distance_from_region_nm,
        TRY_CAST(dir AS DOUBLE) AS bearing_from_region,

        
        CASE
            WHEN TRY_CAST(snapshot_epoch AS DOUBLE) >= 1000000000000
            THEN TRY_CAST(snapshot_epoch AS DOUBLE) / 1000.0
            ELSE TRY_CAST(snapshot_epoch AS DOUBLE)
        END
     AS snapshot_epoch,

        
    source_file,
    TRY_CAST(ingestion_date AS DATE) AS ingestion_date,
    run_id,
    event_id,
    parent_run_id,
    provider,
    region_id,
    CAST(
        TRY(from_iso8601_timestamp(ingested_at))
        AT TIME ZONE 'UTC' AS TIMESTAMP
    ) AS ingested_at,
    sha256


    FROM {bronze}.aircraft_positions
),

enriched AS (
    SELECT *,
        snapshot_epoch - position_age_seconds
            AS observed_epoch,

        CASE
            WHEN aircraft_type IN ('GND', 'EMER')
                OR emitter_category IN ('C1', 'C2')
                THEN 'ground_vehicle'

            WHEN emitter_category IN ('C3', 'C4', 'C5')
                THEN 'ground_obstacle'

            WHEN emitter_category IN (
                'A1', 'A2', 'A3', 'A4',
                'A5', 'A6', 'A7',
                'B1', 'B2', 'B4', 'B6'
            )
                OR (
                    aircraft_type IS NOT NULL
                    AND aircraft_type NOT IN ('UNKN', 'ZZZZ')
                )
                THEN 'aircraft'

            ELSE 'unknown'
        END AS entity_type

    FROM typed
),

validated AS (
    SELECT *,
        CASE
            WHEN 
    run_id IS NULL
    OR ingested_at IS NULL
    OR ingestion_date IS NULL
    OR source_file IS NULL
    OR provider IS NULL

                OR region_id IS NULL
                THEN 'missing_lineage'

            WHEN 
    icao24 IS NULL
    OR NOT regexp_like(icao24, '^[0-9a-f]{6}$')

                THEN 'invalid_icao24'

            WHEN 
    latitude IS NULL
    OR longitude IS NULL
    OR NOT is_finite(latitude)
    OR NOT is_finite(longitude)
    OR latitude NOT BETWEEN -90 AND 90
    OR longitude NOT BETWEEN -180 AND 180

                THEN 'invalid_coordinates'

            WHEN 
        snapshot_epoch IS NULL
        OR NOT is_finite(snapshot_epoch)
        OR snapshot_epoch NOT BETWEEN
            946684800 AND 4102444800
    
                THEN 'invalid_snapshot_timestamp'

            WHEN position_age_seconds IS NULL
                OR NOT is_finite(position_age_seconds)
                OR position_age_seconds NOT BETWEEN 0 AND 86400
                THEN 'invalid_position_age'

            WHEN 
        observed_epoch IS NULL
        OR NOT is_finite(observed_epoch)
        OR observed_epoch NOT BETWEEN
            946684800 AND 4102444800
    
                THEN 'invalid_observed_timestamp'

        END AS rejection_reason

    FROM enriched
)

SELECT *,
    CASE WHEN rejection_reason IS NULL THEN
        
        CAST(
            from_unixtime(snapshot_epoch, 'UTC')
            AS TIMESTAMP
        )
    
    END AS snapshot_at,

    CASE WHEN rejection_reason IS NULL THEN
        
        CAST(
            from_unixtime(observed_epoch, 'UTC')
            AS TIMESTAMP
        )
    
    END AS observed_at,

    CASE WHEN rejection_reason IS NULL THEN
        
        LOWER(
            TO_HEX(
                SHA256(
                    TO_UTF8(
                        CONCAT_WS('|', CAST(icao24 AS VARCHAR), CAST(
    CAST(
        ROUND(observed_epoch * 1000000)
        AS BIGINT
    )
 AS VARCHAR), CAST(latitude AS VARCHAR), CAST(longitude AS VARCHAR))
                    )
                )
            )
        )
    
    END AS observation_id

FROM validated
