WITH regions(region_id) AS (
    VALUES ('LHR'), ('CDG'), ('FRA'), ('AMS'), ('JFK'), ('LAX'), ('ORD'), ('ATL'), ('DFW'), ('DXB'), ('DOH'), ('IST'), ('DEL'), ('BOM'), ('SIN'), ('HKG'), ('HND'), ('SYD'), ('GRU'), ('JNB')
),

ranked AS (
    SELECT *,

        ROW_NUMBER() OVER (
            PARTITION BY iata_code
            ORDER BY

                CASE
                    WHEN airport_type = 'large_airport'
                        THEN 0
                    ELSE 1
                END,

                ingested_at DESC,
                airport_id

        ) AS airport_rank

    FROM {silver}.airports

    WHERE iata_code IS NOT NULL
        AND NOT is_closed
)

SELECT
    LOWER(TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', COALESCE(CAST(r.region_id AS VARCHAR), 'UNKNOWN')))))) AS region_key,

    r.region_id,

    a.airport_name AS region_name,

    a.municipality AS city,

    a.country_code,
    a.continent,

    a.latitude AS center_latitude,

    a.longitude AS center_longitude,

    TRUE AS is_monitored

FROM regions AS r

LEFT JOIN ranked AS a
    ON r.region_id = a.iata_code
    AND a.airport_rank = 1
