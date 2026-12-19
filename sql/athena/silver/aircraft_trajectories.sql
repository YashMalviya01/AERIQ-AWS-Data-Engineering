WITH typed AS (
    SELECT
        LOWER(NULLIF(TRIM(icao24), '')) AS icao24,
        UPPER(NULLIF(TRIM(registration), '')) AS registration,
        UPPER(NULLIF(TRIM(aircraft_type), '')) AS aircraft_type,

        NULLIF(TRIM(aircraft_description), '')
            AS aircraft_description,

        
        CASE
            WHEN TRY_CAST(base_timestamp AS DOUBLE) >= 1000000000000
            THEN TRY_CAST(base_timestamp AS DOUBLE) / 1000.0
            ELSE TRY_CAST(base_timestamp AS DOUBLE)
        END
     AS base_epoch,
        TRY_CAST(offset_seconds AS DOUBLE) AS offset_seconds,

        TRY_CAST(latitude AS DOUBLE) AS latitude,
        TRY_CAST(longitude AS DOUBLE) AS longitude,

        
        CASE
            WHEN regexp_like(
                TRIM(altitude_raw),
                '^[+-]?[0-9]+([.][0-9]+)?$'
            )
            THEN TRY_CAST(altitude_raw AS DOUBLE)
        END
     AS altitude_ft,
        
        CASE
            WHEN LOWER(TRIM(altitude_raw)) = 'ground'
                THEN TRUE
            WHEN 
        CASE
            WHEN regexp_like(
                TRIM(altitude_raw),
                '^[+-]?[0-9]+([.][0-9]+)?$'
            )
            THEN TRY_CAST(altitude_raw AS DOUBLE)
        END
     IS NOT NULL
                THEN FALSE
        END
     AS on_ground,

        TRY_CAST(ground_speed_knots AS DOUBLE) AS ground_speed_knots,
        TRY_CAST(track_degrees AS DOUBLE) AS track_degrees,

        TRY_CAST(trace_flags AS BIGINT) AS trace_flags,

        TRY_CAST(vertical_rate_fpm AS DOUBLE) AS vertical_rate_fpm,

        trace_metadata,
        NULLIF(TRIM(source_type), '') AS source_type,

        TRY_CAST(geometric_altitude_ft AS DOUBLE)
            AS geometric_altitude_ft,

        TRY_CAST(geometric_vertical_rate_fpm AS DOUBLE)
            AS geometric_vertical_rate_fpm,

        TRY_CAST(indicated_airspeed_knots AS DOUBLE)
            AS indicated_airspeed_knots,

        TRY_CAST(roll_degrees AS DOUBLE) AS roll_degrees,

        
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


    FROM {bronze}.aircraft_trajectories
),

enriched AS (
    SELECT *,
        base_epoch + offset_seconds AS observed_epoch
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
        base_epoch IS NULL
        OR NOT is_finite(base_epoch)
        OR base_epoch NOT BETWEEN
            946684800 AND 4102444800
    
                THEN 'invalid_base_timestamp'

            WHEN offset_seconds IS NULL
                OR NOT is_finite(offset_seconds)
                OR offset_seconds NOT BETWEEN 0 AND 604800
                THEN 'invalid_offset'

            WHEN 
        observed_epoch IS NULL
        OR NOT is_finite(observed_epoch)
        OR observed_epoch NOT BETWEEN
            946684800 AND 4102444800
    
                THEN 'invalid_observed_timestamp'

            WHEN observed_epoch >
                to_unixtime(
                    with_timezone(ingested_at, 'UTC')
                ) + 300
                THEN 'future_timestamp'

        END AS rejection_reason

    FROM enriched
)

SELECT *,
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
    
    END AS trajectory_point_id

FROM validated
