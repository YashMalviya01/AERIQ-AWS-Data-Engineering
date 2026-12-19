WITH typed AS (
    SELECT
        LOWER(NULLIF(TRIM(hex), '')) AS icao24,
        UPPER(NULLIF(TRIM(reg_number), '')) AS registration,

        UPPER(NULLIF(TRIM(flight_icao), '')) AS flight_icao,
        UPPER(NULLIF(TRIM(flight_iata), '')) AS flight_iata,

        UPPER(NULLIF(TRIM(dep_icao), '')) AS departure_icao,
        UPPER(NULLIF(TRIM(dep_iata), '')) AS departure_iata,

        UPPER(NULLIF(TRIM(arr_icao), '')) AS arrival_icao,
        UPPER(NULLIF(TRIM(arr_iata), '')) AS arrival_iata,

        UPPER(NULLIF(TRIM(airline_icao), '')) AS airline_icao,
        UPPER(NULLIF(TRIM(aircraft_icao), '')) AS aircraft_type,

        TRY_CAST(lat AS DOUBLE) AS latitude,
        TRY_CAST(lng AS DOUBLE) AS longitude,

        LOWER(NULLIF(TRIM(status), '')) AS flight_status,

        
        CASE
            WHEN TRY_CAST(updated AS DOUBLE) >= 1000000000000
            THEN TRY_CAST(updated AS DOUBLE) / 1000.0
            ELSE TRY_CAST(updated AS DOUBLE)
        END
     AS observed_epoch,

        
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


    FROM {bronze}.flight_routes
),

validated AS (
    SELECT *,
        NOT (
    latitude IS NULL
    OR longitude IS NULL
    OR NOT is_finite(latitude)
    OR NOT is_finite(longitude)
    OR latitude NOT BETWEEN -90 AND 90
    OR longitude NOT BETWEEN -180 AND 180
)
            AS has_valid_coordinates,

        departure_icao IS NOT NULL
            AND arrival_icao IS NOT NULL
            AS has_icao_route,

        departure_iata IS NOT NULL
            AND arrival_iata IS NOT NULL
            AS has_iata_route,

        flight_status = 'en-route'
            AS is_en_route,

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
        observed_epoch IS NULL
        OR NOT is_finite(observed_epoch)
        OR observed_epoch NOT BETWEEN
            946684800 AND 4102444800
    
                THEN 'invalid_timestamp'

            WHEN observed_epoch >
                to_unixtime(
                    with_timezone(ingested_at, 'UTC')
                ) + 300
                THEN 'future_timestamp'

            WHEN flight_status IS NULL
                THEN 'missing_flight_status'

            WHEN flight_status NOT IN (
                'en-route',
                'landed',
                'scheduled'
            )
                THEN 'unknown_flight_status'

        END AS rejection_reason

    FROM typed
)

SELECT *,
    has_icao_route OR has_iata_route
        AS has_complete_route,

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
 AS VARCHAR), CAST(COALESCE(flight_icao, flight_iata, 'UNKNOWN') AS VARCHAR))
                    )
                )
            )
        )
    
    END AS flight_observation_id

FROM validated
