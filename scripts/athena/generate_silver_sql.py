from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SQL_DIR = ROOT / "sql" / "athena" / "silver"


def clean(column):
    return f"NULLIF(TRIM({column}), '')"


def upper(column):
    return f"UPPER({clean(column)})"


def number(column):
    return f"TRY_CAST({column} AS DOUBLE)"


def epoch(column):
    value = number(column)

    return f"""
        CASE
            WHEN {value} >= 1000000000000
            THEN {value} / 1000.0
            ELSE {value}
        END
    """


def timestamp(column):
    return f"""
        CAST(
            from_unixtime({column}, 'UTC')
            AS TIMESTAMP
        )
    """


def hash_id(*columns):
    values = ", ".join(
        f"CAST({column} AS VARCHAR)"
        for column in columns
    )

    return f"""
        LOWER(
            TO_HEX(
                SHA256(
                    TO_UTF8(
                        CONCAT_WS('|', {values})
                    )
                )
            )
        )
    """


def altitude(column):
    return f"""
        CASE
            WHEN regexp_like(
                TRIM({column}),
                '^[+-]?[0-9]+([.][0-9]+)?$'
            )
            THEN TRY_CAST({column} AS DOUBLE)
        END
    """


def ground_status(column):
    return f"""
        CASE
            WHEN LOWER(TRIM({column})) = 'ground'
                THEN TRUE
            WHEN {altitude(column)} IS NOT NULL
                THEN FALSE
        END
    """


lineage = """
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
"""


missing_lineage = """
    run_id IS NULL
    OR ingested_at IS NULL
    OR ingestion_date IS NULL
    OR source_file IS NULL
    OR provider IS NULL
"""


invalid_icao = """
    icao24 IS NULL
    OR NOT regexp_like(icao24, '^[0-9a-f]{6}$')
"""


invalid_coordinates = """
    latitude IS NULL
    OR longitude IS NULL
    OR NOT is_finite(latitude)
    OR NOT is_finite(longitude)
    OR latitude NOT BETWEEN -90 AND 90
    OR longitude NOT BETWEEN -180 AND 180
"""


def invalid_epoch(column):
    return f"""
        {column} IS NULL
        OR NOT is_finite({column})
        OR {column} NOT BETWEEN
            946684800 AND 4102444800
    """


observed_micros = """
    CAST(
        ROUND(observed_epoch * 1000000)
        AS BIGINT
    )
"""


ingested_micros = """
    CAST(
        ROUND(
            to_unixtime(
                with_timezone(ingested_at, 'UTC')
            ) * 1000000
        ) AS BIGINT
    )
"""


position_id = hash_id(
    "icao24",
    observed_micros,
    "latitude",
    "longitude",
)


network_id = hash_id(
    "provider",
    "run_id",
    ingested_micros,
)


flight_id = hash_id(
    "icao24",
    observed_micros,
    "COALESCE(flight_icao, flight_iata, 'UNKNOWN')",
)


# ==========================================
# 1. AIRCRAFT POSITIONS
# ==========================================

positions = f"""
WITH typed AS (
    SELECT
        LOWER({clean('hex')}) AS icao24,
        {upper('flight')} AS callsign,
        {upper('r')} AS registration,
        {upper('t')} AS aircraft_type,
        {clean('type')} AS source_type,

        {number('lat')} AS latitude,
        {number('lon')} AS longitude,

        {altitude('alt_baro')} AS altitude_ft,
        {number('alt_geom')} AS geometric_altitude_ft,
        {ground_status('alt_baro')} AS on_ground,

        {number('gs')} AS ground_speed_knots,
        {number('ias')} AS indicated_airspeed_knots,
        {number('tas')} AS true_airspeed_knots,
        {number('mach')} AS mach,
        {number('track')} AS track_degrees,

        {number('baro_rate')} AS vertical_rate_fpm,
        {number('geom_rate')} AS geometric_vertical_rate_fpm,

        {number('wd')} AS wind_direction,
        {number('ws')} AS wind_speed_knots,
        {number('oat')} AS outside_air_temperature,
        {number('tat')} AS total_air_temperature,

        {clean('squawk')} AS squawk,
        {clean('emergency')} AS emergency,
        {upper('category')} AS emitter_category,

        {number('seen')} AS message_age_seconds,
        {number('seen_pos')} AS position_age_seconds,

        TRY_CAST(messages AS BIGINT) AS message_count,
        {number('rssi')} AS rssi,

        TRY_CAST(nic AS BIGINT) AS nic,
        TRY_CAST(nac_p AS BIGINT) AS nac_p,
        TRY_CAST(nac_v AS BIGINT) AS nac_v,

        {number('dst')} AS distance_from_region_nm,
        {number('dir')} AS bearing_from_region,

        {epoch('snapshot_epoch')} AS snapshot_epoch,

        {lineage}

    FROM {{bronze}}.aircraft_positions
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
            WHEN {missing_lineage}
                OR region_id IS NULL
                THEN 'missing_lineage'

            WHEN {invalid_icao}
                THEN 'invalid_icao24'

            WHEN {invalid_coordinates}
                THEN 'invalid_coordinates'

            WHEN {invalid_epoch('snapshot_epoch')}
                THEN 'invalid_snapshot_timestamp'

            WHEN position_age_seconds IS NULL
                OR NOT is_finite(position_age_seconds)
                OR position_age_seconds NOT BETWEEN 0 AND 86400
                THEN 'invalid_position_age'

            WHEN {invalid_epoch('observed_epoch')}
                THEN 'invalid_observed_timestamp'

        END AS rejection_reason

    FROM enriched
)

SELECT *,
    CASE WHEN rejection_reason IS NULL THEN
        {timestamp('snapshot_epoch')}
    END AS snapshot_at,

    CASE WHEN rejection_reason IS NULL THEN
        {timestamp('observed_epoch')}
    END AS observed_at,

    CASE WHEN rejection_reason IS NULL THEN
        {position_id}
    END AS observation_id

FROM validated
"""


# ==========================================
# 2. AIRCRAFT TRAJECTORIES
# ==========================================

trajectories = f"""
WITH typed AS (
    SELECT
        LOWER({clean('icao24')}) AS icao24,
        {upper('registration')} AS registration,
        {upper('aircraft_type')} AS aircraft_type,

        {clean('aircraft_description')}
            AS aircraft_description,

        {epoch('base_timestamp')} AS base_epoch,
        {number('offset_seconds')} AS offset_seconds,

        {number('latitude')} AS latitude,
        {number('longitude')} AS longitude,

        {altitude('altitude_raw')} AS altitude_ft,
        {ground_status('altitude_raw')} AS on_ground,

        {number('ground_speed_knots')} AS ground_speed_knots,
        {number('track_degrees')} AS track_degrees,

        TRY_CAST(trace_flags AS BIGINT) AS trace_flags,

        {number('vertical_rate_fpm')} AS vertical_rate_fpm,

        trace_metadata,
        {clean('source_type')} AS source_type,

        {number('geometric_altitude_ft')}
            AS geometric_altitude_ft,

        {number('geometric_vertical_rate_fpm')}
            AS geometric_vertical_rate_fpm,

        {number('indicated_airspeed_knots')}
            AS indicated_airspeed_knots,

        {number('roll_degrees')} AS roll_degrees,

        {lineage}

    FROM {{bronze}}.aircraft_trajectories
),

enriched AS (
    SELECT *,
        base_epoch + offset_seconds AS observed_epoch
    FROM typed
),

validated AS (
    SELECT *,
        CASE
            WHEN {missing_lineage}
                THEN 'missing_lineage'

            WHEN {invalid_icao}
                THEN 'invalid_icao24'

            WHEN {invalid_coordinates}
                THEN 'invalid_coordinates'

            WHEN {invalid_epoch('base_epoch')}
                THEN 'invalid_base_timestamp'

            WHEN offset_seconds IS NULL
                OR NOT is_finite(offset_seconds)
                OR offset_seconds NOT BETWEEN 0 AND 604800
                THEN 'invalid_offset'

            WHEN {invalid_epoch('observed_epoch')}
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
        {timestamp('observed_epoch')}
    END AS observed_at,

    CASE WHEN rejection_reason IS NULL THEN
        {position_id}
    END AS trajectory_point_id

FROM validated
"""


# ==========================================
# 3. AIRPORTS
# ==========================================

airports = f"""
WITH typed AS (
    SELECT
        TRY_CAST(a.id AS BIGINT) AS airport_id,

        {upper('a.ident')} AS ident,
        {clean('a.type')} AS airport_type,
        {clean('a.name')} AS airport_name,

        {number('a.latitude_deg')} AS latitude,
        {number('a.longitude_deg')} AS longitude,
        {number('a.elevation_ft')} AS elevation_ft,

        {upper('a.continent')} AS continent,
        {upper('a.iso_country')} AS country_code,
        {upper('a.iso_region')} AS region_code,
        {clean('a.municipality')} AS municipality,

        CASE LOWER(TRIM(a.scheduled_service))
            WHEN 'yes' THEN TRUE
            WHEN 'no' THEN FALSE
        END AS scheduled_service,

        {upper('a.icao_code')} AS icao_code,
        {upper('a.iata_code')} AS iata_code,
        {upper('a.gps_code')} AS gps_code,
        {upper('a.local_code')} AS local_code,

        {clean('a.home_link')} AS home_link,
        {clean('a.wikipedia_link')} AS wikipedia_link,
        {clean('a.keywords')} AS keywords,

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

    FROM {{bronze}}.airports AS a

    LEFT JOIN {{bronze}}.source_inventory AS i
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
        WHEN {missing_lineage}
            THEN 'missing_lineage'

        WHEN airport_id IS NULL OR airport_id <= 0
            THEN 'invalid_airport_id'

        WHEN ident IS NULL
            THEN 'missing_ident'

        WHEN airport_name IS NULL
            THEN 'missing_airport_name'

        WHEN {invalid_coordinates}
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
"""


# ==========================================
# 4. NETWORK STATISTICS
# ==========================================

network = f"""
WITH typed AS (
    SELECT
        TRY_CAST(aircraft_count AS BIGINT)
            AS aircraft_count,

        TRY_CAST(beast_count AS BIGINT)
            AS beast_count,

        TRY_CAST(mlat_count AS BIGINT)
            AS mlat_count,

        {lineage}

    FROM {{bronze}}.network_statistics
),

validated AS (
    SELECT *,
        CASE
            WHEN {missing_lineage}
                THEN 'missing_lineage'

            WHEN aircraft_count IS NULL
                OR beast_count IS NULL
                OR mlat_count IS NULL
                OR aircraft_count < 0
                OR beast_count < 0
                OR mlat_count < 0
                THEN 'invalid_network_counts'

        END AS rejection_reason

    FROM typed
)

SELECT *,
    ingested_at AS snapshot_at,
    'ingestion_metadata' AS timestamp_source,

    CASE WHEN rejection_reason IS NULL THEN
        {network_id}
    END AS snapshot_id

FROM validated
"""


# ==========================================
# 5. FLIGHT ROUTES
# ==========================================

routes = f"""
WITH typed AS (
    SELECT
        LOWER({clean('hex')}) AS icao24,
        {upper('reg_number')} AS registration,

        {upper('flight_icao')} AS flight_icao,
        {upper('flight_iata')} AS flight_iata,

        {upper('dep_icao')} AS departure_icao,
        {upper('dep_iata')} AS departure_iata,

        {upper('arr_icao')} AS arrival_icao,
        {upper('arr_iata')} AS arrival_iata,

        {upper('airline_icao')} AS airline_icao,
        {upper('aircraft_icao')} AS aircraft_type,

        {number('lat')} AS latitude,
        {number('lng')} AS longitude,

        LOWER({clean('status')}) AS flight_status,

        {epoch('updated')} AS observed_epoch,

        {lineage}

    FROM {{bronze}}.flight_routes
),

validated AS (
    SELECT *,
        NOT ({invalid_coordinates})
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
            WHEN {missing_lineage}
                THEN 'missing_lineage'

            WHEN {invalid_icao}
                THEN 'invalid_icao24'

            WHEN {invalid_epoch('observed_epoch')}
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
        {timestamp('observed_epoch')}
    END AS observed_at,

    CASE WHEN rejection_reason IS NULL THEN
        {flight_id}
    END AS flight_observation_id

FROM validated
"""


# ==========================================
# GENERATE SQL FILES
# ==========================================

def main():

    SQL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    queries = {
        "aircraft_positions": positions,
        "aircraft_trajectories": trajectories,
        "airports": airports,
        "network_statistics": network,
        "flight_routes": routes,
    }

    for dataset, sql in queries.items():

        path = SQL_DIR / f"{dataset}.sql"

        content = sql.strip() + "\n"

        if not content.strip():
            raise ValueError(
                f"Empty SQL generated for {dataset}"
            )

        path.write_text(
            content,
            encoding="utf-8",
        )

        print(
            f"CREATED: {path.relative_to(ROOT)} "
            f"({len(content.splitlines())} lines)"
        )

    print("\nSUCCESS: All five Silver SQL files generated.")


if __name__ == "__main__":
    main()