WITH combined AS (
    SELECT
        icao24,
        registration,
        aircraft_type,
        observed_at,
        provider,
        source_file
    FROM {silver}.aircraft_positions

    UNION ALL

    SELECT
        icao24,
        registration,
        aircraft_type,
        observed_at,
        provider,
        source_file
    FROM {silver}.aircraft_trajectories

    UNION ALL

    SELECT
        icao24,
        registration,
        aircraft_type,
        observed_at,
        provider,
        source_file
    FROM {silver}.flight_routes
),

aggregated AS (
    SELECT
        icao24,

        max_by(registration, observed_at)
            FILTER (WHERE registration IS NOT NULL)
            AS registration,

        max_by(aircraft_type, observed_at)
            FILTER (WHERE aircraft_type IS NOT NULL)
            AS aircraft_type,

        MIN(observed_at) AS first_observed_at,
        MAX(observed_at) AS last_observed_at,

        COUNT(*) AS source_observations,

        COUNT(DISTINCT provider) AS provider_count

    FROM combined
    GROUP BY icao24
)

SELECT
    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(icao24 AS VARCHAR), 'UNKNOWN')))))) AS aircraft_key,

    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(COALESCE(aircraft_type, 'UNKNOWN') AS VARCHAR), 'UNKNOWN')))))) AS aircraft_type_key,

    *

FROM aggregated
