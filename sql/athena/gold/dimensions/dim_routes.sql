WITH routes AS (
    SELECT

        CASE
            WHEN has_icao_route THEN 'ICAO'
            ELSE 'IATA'
        END AS code_system,

        CASE
            WHEN has_icao_route THEN departure_icao
            ELSE departure_iata
        END AS departure_code,

        CASE
            WHEN has_icao_route THEN arrival_icao
            ELSE arrival_iata
        END AS arrival_code,

        icao24,
        observed_at

    FROM {silver}.flight_routes

    WHERE has_complete_route
),

aggregated AS (
    SELECT
        code_system,
        departure_code,
        arrival_code,

        COUNT(*) AS sampled_flight_observations,

        COUNT(DISTINCT icao24) AS unique_aircraft,

        MIN(observed_at) AS first_observed_at,

        MAX(observed_at) AS last_observed_at

    FROM routes

    GROUP BY 1, 2, 3
),

airport_codes AS (
    SELECT
        'ICAO' AS code_system,
        icao_code AS airport_code,
        airport_id,
        airport_name,
        latitude,
        longitude,
        ingested_at

    FROM {silver}.airports

    WHERE icao_code IS NOT NULL
        AND NOT is_closed

    UNION ALL

    SELECT
        'IATA' AS code_system,
        iata_code AS airport_code,
        airport_id,
        airport_name,
        latitude,
        longitude,
        ingested_at

    FROM {silver}.airports

    WHERE iata_code IS NOT NULL
        AND NOT is_closed
),

ranked_airports AS (
    SELECT *,

        ROW_NUMBER() OVER (
            PARTITION BY code_system, airport_code
            ORDER BY ingested_at DESC, airport_id
        ) AS code_rank

    FROM airport_codes
)

SELECT
    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(r.code_system AS VARCHAR), 'UNKNOWN'), COALESCE(CAST(r.departure_code AS VARCHAR), 'UNKNOWN'), COALESCE(CAST(r.arrival_code AS VARCHAR), 'UNKNOWN')))))) AS route_key,

    r.*,

    CASE WHEN d.airport_id IS NOT NULL THEN
        LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(d.airport_id AS VARCHAR), 'UNKNOWN'))))))
    END AS departure_airport_key,

    CASE WHEN a.airport_id IS NOT NULL THEN
        LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(a.airport_id AS VARCHAR), 'UNKNOWN'))))))
    END AS arrival_airport_key,

    d.airport_name AS departure_airport_name,

    a.airport_name AS arrival_airport_name,

    d.latitude AS departure_latitude,
    d.longitude AS departure_longitude,

    a.latitude AS arrival_latitude,
    a.longitude AS arrival_longitude,

    d.airport_id IS NOT NULL
        AND a.airport_id IS NOT NULL
        AS has_resolved_airports

FROM aggregated AS r

LEFT JOIN ranked_airports AS d
    ON r.code_system = d.code_system
    AND r.departure_code = d.airport_code
    AND d.code_rank = 1

LEFT JOIN ranked_airports AS a
    ON r.code_system = a.code_system
    AND r.arrival_code = a.airport_code
    AND a.code_rank = 1
