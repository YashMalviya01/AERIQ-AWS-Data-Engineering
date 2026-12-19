WITH ranked AS (
    SELECT *,

        ROW_NUMBER() OVER (
            PARTITION BY airport_id
            ORDER BY ingested_at DESC, source_file
        ) AS airport_rank

    FROM {silver}.airports
)

SELECT
    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(airport_id AS VARCHAR), 'UNKNOWN')))))) AS airport_key,

    airport_id,
    ident,
    airport_name,
    airport_type,
    latitude,
    longitude,
    elevation_ft,
    continent,
    country_code,
    region_code,
    municipality,
    scheduled_service,
    icao_code,
    iata_code,
    gps_code,
    local_code,
    is_major_airport,
    is_closed,
    home_link,
    wikipedia_link,

    ingested_at AS last_updated_at

FROM ranked

WHERE airport_rank = 1
