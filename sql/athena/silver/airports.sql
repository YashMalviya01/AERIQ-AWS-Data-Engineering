WITH typed AS (
    SELECT
        TRY_CAST(a.id AS BIGINT) AS airport_id,

        UPPER(NULLIF(TRIM(a.ident), '')) AS ident,
        NULLIF(TRIM(a.type), '') AS airport_type,
        NULLIF(TRIM(a.name), '') AS airport_name,

        TRY_CAST(a.latitude_deg AS DOUBLE) AS latitude,
        TRY_CAST(a.longitude_deg AS DOUBLE) AS longitude,
        TRY_CAST(a.elevation_ft AS DOUBLE) AS elevation_ft,

        UPPER(NULLIF(TRIM(a.continent), '')) AS continent,
        UPPER(NULLIF(TRIM(a.iso_country), '')) AS country_code,
        UPPER(NULLIF(TRIM(a.iso_region), '')) AS region_code,
        NULLIF(TRIM(a.municipality), '') AS municipality,

        CASE LOWER(TRIM(a.scheduled_service))
            WHEN 'yes' THEN TRUE
            WHEN 'no' THEN FALSE
        END AS scheduled_service,

        UPPER(NULLIF(TRIM(a.icao_code), '')) AS icao_code,
        UPPER(NULLIF(TRIM(a.iata_code), '')) AS iata_code,
        UPPER(NULLIF(TRIM(a.gps_code), '')) AS gps_code,
        UPPER(NULLIF(TRIM(a.local_code), '')) AS local_code,

        NULLIF(TRIM(a.home_link), '') AS home_link,
        NULLIF(TRIM(a.wikipedia_link), '') AS wikipedia_link,
        NULLIF(TRIM(a.keywords), '') AS keywords,

        a."$path" AS source_file,

        TRY_CAST(i.ingestion_date AS DATE)
            AS ingestion_date,

        i.run_id,
        i.event_id,
        i.parent_run_id,
        i.provider,
        i.region_id,

        CAST(
            TRY(from_iso8601_timestamp(i.ingested_at))
            AT TIME ZONE 'UTC' AS TIMESTAMP
        ) AS ingested_at,

        i.sha256

    FROM {bronze}.airports AS a

    LEFT JOIN {bronze}.source_inventory AS i
        ON a."$path" = i.source_file
        AND i.dataset = 'airports'
)

SELECT *,
    airport_type IN (
        'large_airport',
        'medium_airport'
    ) AS is_major_airport,

    airport_type = 'closed' AS is_closed,

    CASE
        WHEN 
    run_id IS NULL
    OR ingested_at IS NULL
    OR ingestion_date IS NULL
    OR source_file IS NULL
    OR provider IS NULL

            THEN 'missing_lineage'

        WHEN airport_id IS NULL OR airport_id <= 0
            THEN 'invalid_airport_id'

        WHEN ident IS NULL
            THEN 'missing_ident'

        WHEN airport_name IS NULL
            THEN 'missing_airport_name'

        WHEN 
    latitude IS NULL
    OR longitude IS NULL
    OR NOT is_finite(latitude)
    OR NOT is_finite(longitude)
    OR latitude NOT BETWEEN -90 AND 90
    OR longitude NOT BETWEEN -180 AND 180

            THEN 'invalid_coordinates'

        WHEN airport_type IS NULL
            OR airport_type NOT IN (
                'large_airport',
                'medium_airport',
                'small_airport',
                'heliport',
                'seaplane_base',
                'balloonport',
                'closed'
            )
            THEN 'invalid_airport_type'

    END AS rejection_reason

FROM typed
