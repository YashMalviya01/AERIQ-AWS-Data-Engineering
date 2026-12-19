from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GOLD_DIR = ROOT / "sql" / "athena" / "gold"

S = "{silver}"

REGIONS = (
    "LHR", "CDG", "FRA", "AMS", "JFK",
    "LAX", "ORD", "ATL", "DFW", "DXB",
    "DOH", "IST", "DEL", "BOM", "SIN",
    "HKG", "HND", "SYD", "GRU", "JNB",
)


# ==========================================
# COMMON SQL HELPERS
# ==========================================

def key(*columns):

    values = ", ".join(
        f"COALESCE(CAST({c} AS VARCHAR), 'UNKNOWN')"
        for c in columns
    )

    expression = f"CONCAT_WS('|', {values})"

    expression = f"TO_UTF8({expression})"
    expression = f"SHA256({expression})"
    expression = f"TO_HEX({expression})"
    expression = f"LOWER({expression})"

    return expression


def date_key(column):

    return (
        f"CAST(date_format({column}, '%Y%m%d') "
        "AS INTEGER)"
    )


def time_key(column):

    return (
        f"CAST(hour({column}) * 100 "
        f"+ minute({column}) AS INTEGER)"
    )


def type_key(column):

    return key(
        f"COALESCE({column}, 'UNKNOWN')"
    )


# ==========================================
# DIMENSION 1: AIRCRAFT
# ==========================================

dim_aircraft = f"""
WITH combined AS (
    SELECT
        icao24,
        registration,
        aircraft_type,
        observed_at,
        provider,
        source_file
    FROM {S}.aircraft_positions

    UNION ALL

    SELECT
        icao24,
        registration,
        aircraft_type,
        observed_at,
        provider,
        source_file
    FROM {S}.aircraft_trajectories

    UNION ALL

    SELECT
        icao24,
        registration,
        aircraft_type,
        observed_at,
        provider,
        source_file
    FROM {S}.flight_routes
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
    {key('icao24')} AS aircraft_key,

    {type_key('aircraft_type')} AS aircraft_type_key,

    *

FROM aggregated
"""


# ==========================================
# DIMENSION 2: AIRCRAFT TYPE
# ==========================================

dim_aircraft_type = f"""
WITH combined AS (
    SELECT aircraft_type
    FROM {S}.aircraft_positions

    UNION ALL

    SELECT aircraft_type
    FROM {S}.aircraft_trajectories

    UNION ALL

    SELECT aircraft_type
    FROM {S}.flight_routes

    UNION ALL

    SELECT 'UNKNOWN' AS aircraft_type
),

types AS (
    SELECT DISTINCT
        COALESCE(
            aircraft_type,
            'UNKNOWN'
        ) AS aircraft_type
    FROM combined
),

descriptions AS (
    SELECT
        aircraft_type,

        MAX(aircraft_description)
            AS aircraft_description

    FROM {S}.aircraft_trajectories

    WHERE aircraft_type IS NOT NULL

    GROUP BY aircraft_type
)

SELECT
    {key('t.aircraft_type')} AS aircraft_type_key,

    t.aircraft_type,

    d.aircraft_description,

    CASE
        WHEN t.aircraft_type IN ('GND', 'EMER')
            THEN 'ground_vehicle'

        WHEN t.aircraft_type IN (
            'UNKNOWN', 'UNKN', 'ZZZZ'
        )
            THEN 'unknown'

        ELSE 'aircraft'

    END AS type_category

FROM types AS t

LEFT JOIN descriptions AS d
    ON t.aircraft_type = d.aircraft_type
"""


# ==========================================
# DIMENSION 3: AIRPORTS
# ==========================================

dim_airports = f"""
WITH ranked AS (
    SELECT *,

        ROW_NUMBER() OVER (
            PARTITION BY airport_id
            ORDER BY ingested_at DESC, source_file
        ) AS airport_rank

    FROM {S}.airports
)

SELECT
    {key('airport_id')} AS airport_key,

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
"""


# ==========================================
# DIMENSION 4: ROUTES
# ==========================================

dim_routes = f"""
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

    FROM {S}.flight_routes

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

    FROM {S}.airports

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

    FROM {S}.airports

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
    {key(
        'r.code_system',
        'r.departure_code',
        'r.arrival_code'
    )} AS route_key,

    r.*,

    CASE WHEN d.airport_id IS NOT NULL THEN
        {key('d.airport_id')}
    END AS departure_airport_key,

    CASE WHEN a.airport_id IS NOT NULL THEN
        {key('a.airport_id')}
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
"""


# ==========================================
# DIMENSION 5: REGIONS
# ==========================================

region_values = ", ".join(
    f"('{region}')"
    for region in REGIONS
)


dim_regions = f"""
WITH regions(region_id) AS (
    VALUES {region_values}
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

    FROM {S}.airports

    WHERE iata_code IS NOT NULL
        AND NOT is_closed
)

SELECT
    {key('r.region_id')} AS region_key,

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
"""


# ==========================================
# DIMENSION 6: DATE
# ==========================================

dim_date = f"""
WITH observations AS (
    SELECT
        CAST(observed_at AS DATE)
            AS observation_date
    FROM {S}.aircraft_positions

    UNION ALL

    SELECT CAST(snapshot_at AS DATE)
    FROM {S}.aircraft_positions

    UNION ALL

    SELECT CAST(observed_at AS DATE)
    FROM {S}.aircraft_trajectories

    UNION ALL

    SELECT CAST(observed_at AS DATE)
    FROM {S}.flight_routes

    UNION ALL

    SELECT CAST(snapshot_at AS DATE)
    FROM {S}.network_statistics
),

bounds AS (
    SELECT
        MIN(observation_date) AS start_date,

        MAX(observation_date) AS end_date

    FROM observations
),

calendar AS (
    SELECT CAST(calendar_date AS DATE) AS calendar_date

    FROM bounds

    CROSS JOIN UNNEST(
        sequence(
            start_date,
            end_date,
            INTERVAL '1' DAY
        )
    ) AS t(calendar_date)
)

SELECT
    {date_key('CAST(calendar_date AS TIMESTAMP)')}
        AS date_key,

    calendar_date,

    year(calendar_date) AS calendar_year,

    quarter(calendar_date) AS calendar_quarter,

    month(calendar_date) AS calendar_month,

    day(calendar_date) AS day_of_month,

    day_of_week(calendar_date) AS day_of_week,

    week(calendar_date) AS week_of_year,

    date_format(
        CAST(calendar_date AS TIMESTAMP),
        '%M'
    ) AS month_name,

    date_format(
        CAST(calendar_date AS TIMESTAMP),
        '%W'
    ) AS day_name,

    day_of_week(calendar_date) IN (6, 7)
        AS is_weekend

FROM calendar
"""


# ==========================================
# DIMENSION 7: TIME
# ==========================================

dim_time = """
SELECT
    CAST(h * 100 + m AS INTEGER) AS time_key,

    h AS hour_of_day,

    m AS minute_of_hour,

    h * 60 + m AS minute_of_day,

    CONCAT(
        LPAD(CAST(h AS VARCHAR), 2, '0'),
        ':',
        LPAD(CAST(m AS VARCHAR), 2, '0')
    ) AS time_label,

    CASE
        WHEN h < 6 THEN 'night'
        WHEN h < 12 THEN 'morning'
        WHEN h < 18 THEN 'afternoon'
        ELSE 'evening'
    END AS day_period,

    'UTC' AS timezone

FROM UNNEST(sequence(0, 23)) AS hours(h)

CROSS JOIN UNNEST(sequence(0, 59)) AS minutes(m)
"""


# ==========================================
# FACT 1: AIRCRAFT POSITIONS
# ==========================================

fact_aircraft_positions = f"""
SELECT
    {key('observation_id', 'region_id')}
        AS position_key,

    {key('icao24')} AS aircraft_key,

    {type_key('aircraft_type')} AS aircraft_type_key,

    {key('region_id')} AS region_key,

    {date_key('observed_at')} AS date_key,

    {time_key('observed_at')} AS time_key,

    observation_id,
    icao24,
    region_id,
    callsign,
    registration,
    aircraft_type,
    entity_type,
    source_type,
    observed_at,
    snapshot_at,
    latitude,
    longitude,
    altitude_ft,
    geometric_altitude_ft,
    on_ground,
    ground_speed_knots,
    indicated_airspeed_knots,
    true_airspeed_knots,
    mach,
    track_degrees,
    vertical_rate_fpm,
    geometric_vertical_rate_fpm,
    squawk,
    emergency,
    position_age_seconds,
    message_age_seconds,
    message_count,
    rssi,
    distance_from_region_nm,
    bearing_from_region,
    provider,
    source_file,
    run_id,
    ingested_at

FROM {S}.aircraft_positions
"""


# ==========================================
# FACT 2: AIRCRAFT TRAJECTORIES
# ==========================================

fact_aircraft_trajectories = f"""
SELECT
    trajectory_point_id AS trajectory_key,

    {key('icao24')} AS aircraft_key,

    {type_key('aircraft_type')} AS aircraft_type_key,

    {date_key('observed_at')} AS date_key,

    {time_key('observed_at')} AS time_key,

    icao24,
    registration,
    aircraft_type,
    observed_at,
    latitude,
    longitude,
    altitude_ft,
    geometric_altitude_ft,
    ground_speed_knots,
    indicated_airspeed_knots,
    track_degrees,
    vertical_rate_fpm,
    geometric_vertical_rate_fpm,
    roll_degrees,
    on_ground,
    offset_seconds,
    trace_flags,
    source_type,
    provider,
    source_file,
    run_id,
    ingested_at

FROM {S}.aircraft_trajectories
"""


# ==========================================
# FACT 3: REGIONAL TRAFFIC
# ==========================================

fact_regional_traffic = f"""
SELECT
    {key('region_id', 'snapshot_epoch')}
        AS traffic_key,

    {key('region_id')} AS region_key,

    {date_key('snapshot_at')} AS date_key,

    {time_key('snapshot_at')} AS time_key,

    region_id,
    snapshot_epoch,
    snapshot_at,

    COUNT(*) AS total_observations,

    COUNT(DISTINCT icao24) AS unique_entities,

    COUNT(DISTINCT CASE
        WHEN entity_type = 'aircraft'
        THEN icao24
    END) AS unique_aircraft,

    COUNT_IF(entity_type = 'aircraft')
        AS aircraft_observations,

    COUNT_IF(
        entity_type = 'aircraft'
        AND on_ground = FALSE
    ) AS airborne_observations,

    COUNT_IF(
        entity_type = 'aircraft'
        AND on_ground = TRUE
    ) AS ground_aircraft_observations,

    COUNT_IF(entity_type = 'ground_vehicle')
        AS ground_vehicle_observations,

    COUNT_IF(entity_type = 'ground_obstacle')
        AS ground_obstacle_observations,

    COUNT_IF(entity_type = 'unknown')
        AS unknown_entity_observations,

    AVG(altitude_ft) FILTER (
        WHERE entity_type = 'aircraft'
            AND on_ground = FALSE
            AND is_finite(altitude_ft)
    ) AS avg_airborne_altitude_ft,

    AVG(ground_speed_knots) FILTER (
        WHERE entity_type = 'aircraft'
            AND is_finite(ground_speed_knots)
    ) AS avg_ground_speed_knots

FROM {S}.aircraft_positions

GROUP BY
    region_id,
    snapshot_epoch,
    snapshot_at
"""


# ==========================================
# FACT 4: ALTITUDE DISTRIBUTION
# ==========================================

fact_altitude_distribution = f"""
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

    FROM {S}.aircraft_positions

    WHERE entity_type = 'aircraft'
)

SELECT
    {key(
        'region_id',
        'snapshot_epoch',
        'altitude_band'
    )} AS altitude_distribution_key,

    {key('region_id')} AS region_key,

    {date_key('snapshot_at')} AS date_key,

    {time_key('snapshot_at')} AS time_key,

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
"""


# ==========================================
# FACT 5: SPEED DISTRIBUTION
# ==========================================

fact_speed_distribution = f"""
WITH classified AS (
    SELECT
        region_id,
        snapshot_epoch,
        snapshot_at,
        icao24,

        CASE
            WHEN ground_speed_knots IS NULL
                OR NOT is_finite(ground_speed_knots)
                OR ground_speed_knots < 0
                THEN 'unknown'

            WHEN ground_speed_knots < 100
                THEN 'below_100'

            WHEN ground_speed_knots < 250
                THEN '100_249'

            WHEN ground_speed_knots < 400
                THEN '250_399'

            WHEN ground_speed_knots < 500
                THEN '400_499'

            ELSE '500_plus'

        END AS speed_band

    FROM {S}.aircraft_positions

    WHERE entity_type = 'aircraft'
)

SELECT
    {key(
        'region_id',
        'snapshot_epoch',
        'speed_band'
    )} AS speed_distribution_key,

    {key('region_id')} AS region_key,

    {date_key('snapshot_at')} AS date_key,

    {time_key('snapshot_at')} AS time_key,

    region_id,
    snapshot_epoch,
    snapshot_at,
    speed_band,

    COUNT(*) AS observation_count,

    COUNT(DISTINCT icao24) AS unique_aircraft

FROM classified

GROUP BY
    region_id,
    snapshot_epoch,
    snapshot_at,
    speed_band
"""


# ==========================================
# FACT 6: NETWORK STATISTICS
# ==========================================

fact_network_statistics = f"""
SELECT
    snapshot_id AS network_key,

    {date_key('snapshot_at')} AS date_key,

    {time_key('snapshot_at')} AS time_key,

    snapshot_at,
    aircraft_count,
    beast_count,
    mlat_count,
    timestamp_source,
    provider,
    source_file,
    run_id,
    ingested_at

FROM {S}.network_statistics
"""


# ==========================================
# FACT 7: ATMOSPHERIC CONDITIONS
# ==========================================

fact_atmospheric_conditions = f"""
SELECT
    {key('observation_id', 'region_id')}
        AS atmosphere_key,

    {key('icao24')} AS aircraft_key,

    {key('region_id')} AS region_key,

    {date_key('observed_at')} AS date_key,

    {time_key('observed_at')} AS time_key,

    observation_id,
    icao24,
    region_id,
    observed_at,
    latitude,
    longitude,
    altitude_ft,

    CASE
        WHEN is_finite(wind_direction)
            AND wind_direction BETWEEN 0 AND 360
        THEN wind_direction
    END AS wind_direction,

    CASE
        WHEN is_finite(wind_speed_knots)
            AND wind_speed_knots >= 0
        THEN wind_speed_knots
    END AS wind_speed_knots,

    CASE
        WHEN is_finite(outside_air_temperature)
        THEN outside_air_temperature
    END AS outside_air_temperature,

    CASE
        WHEN is_finite(total_air_temperature)
        THEN total_air_temperature
    END AS total_air_temperature,

    provider,
    source_file,
    run_id

FROM {S}.aircraft_positions

WHERE entity_type = 'aircraft'

    AND (
        (
            is_finite(wind_direction)
            AND wind_direction BETWEEN 0 AND 360
        )
        OR (
            is_finite(wind_speed_knots)
            AND wind_speed_knots >= 0
        )
        OR is_finite(outside_air_temperature)
        OR is_finite(total_air_temperature)
    )
"""


# ==========================================
# FACT 8: DAILY TRAFFIC
# ==========================================

fact_daily_traffic = f"""
SELECT
    {key('CAST(snapshot_at AS DATE)', 'region_id')}
        AS daily_traffic_key,

    {key('region_id')} AS region_key,

    {date_key('snapshot_at')} AS date_key,

    CAST(snapshot_at AS DATE) AS traffic_date,

    region_id,

    COUNT(DISTINCT snapshot_epoch)
        AS snapshots_collected,

    COUNT(*) AS total_observations,

    COUNT_IF(entity_type = 'aircraft')
        AS aircraft_observations,

    COUNT(DISTINCT CASE
        WHEN entity_type = 'aircraft'
        THEN icao24
    END) AS unique_aircraft_observed,

    COUNT_IF(
        entity_type = 'aircraft'
        AND on_ground = FALSE
    ) AS airborne_observations,

    COUNT_IF(
        entity_type = 'aircraft'
        AND on_ground = TRUE
    ) AS ground_aircraft_observations,

    MIN(snapshot_at) AS first_snapshot_at,

    MAX(snapshot_at) AS last_snapshot_at,

    'sampled_regional_traffic' AS measurement_scope

FROM {S}.aircraft_positions

GROUP BY
    CAST(snapshot_at AS DATE),
    {date_key('snapshot_at')},
    region_id
"""


# ==========================================
# GOLD TABLE REGISTRY
# ==========================================

DIMENSIONS = {
    "dim_aircraft": dim_aircraft,
    "dim_aircraft_type": dim_aircraft_type,
    "dim_airports": dim_airports,
    "dim_routes": dim_routes,
    "dim_regions": dim_regions,
    "dim_date": dim_date,
    "dim_time": dim_time,
}


FACTS = {
    "fact_aircraft_positions":
        fact_aircraft_positions,

    "fact_aircraft_trajectories":
        fact_aircraft_trajectories,

    "fact_regional_traffic":
        fact_regional_traffic,

    "fact_altitude_distribution":
        fact_altitude_distribution,

    "fact_speed_distribution":
        fact_speed_distribution,

    "fact_network_statistics":
        fact_network_statistics,

    "fact_atmospheric_conditions":
        fact_atmospheric_conditions,

    "fact_daily_traffic":
        fact_daily_traffic,
}


# ==========================================
# SQL PARENTHESIS VALIDATION
# ==========================================

def validate_parentheses(sql, name):

    depth = 0
    inside_string = False
    index = 0

    while index < len(sql):

        character = sql[index]

        if character == "'":

            if (
                inside_string
                and index + 1 < len(sql)
                and sql[index + 1] == "'"
            ):

                index += 2
                continue

            inside_string = not inside_string

        elif not inside_string:

            if character == "(":
                depth += 1

            elif character == ")":
                depth -= 1

                if depth < 0:
                    raise ValueError(
                        f"{name}: extra closing parenthesis "
                        f"at character {index}"
                    )

        index += 1

    if inside_string:
        raise ValueError(
            f"{name}: unclosed SQL string"
        )

    if depth != 0:
        raise ValueError(
            f"{name}: unbalanced parentheses "
            f"(depth={depth})"
        )


# ==========================================
# GENERATE ALL 15 GOLD SQL FILES
# ==========================================

def main():

    if len(DIMENSIONS) != 7:
        raise RuntimeError(
            "Expected exactly 7 dimensions."
        )

    if len(FACTS) != 8:
        raise RuntimeError(
            "Expected exactly 8 facts."
        )

    groups = (
        ("dimensions", DIMENSIONS),
        ("facts", FACTS),
    )

    # Validate all transformations before writing files.

    for category, queries in groups:

        for name, sql in queries.items():

            if not sql.strip():
                raise RuntimeError(
                    f"Empty SQL: {name}"
                )

            validate_parentheses(sql, name)

            print(
                f"PASS: {name} SQL parentheses"
            )

    print(
        "\nSUCCESS: All 15 SQL structural checks passed."
    )

    generated = 0

    for category, queries in groups:

        directory = GOLD_DIR / category

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        for name, sql in queries.items():

            content = sql.strip() + "\n"

            path = directory / f"{name}.sql"

            path.write_text(
                content,
                encoding="utf-8",
            )

            generated += 1

            print(
                f"CREATED: {path.relative_to(ROOT)} "
                f"({len(content.splitlines())} lines)"
            )

    if generated != 15:
        raise RuntimeError(
            "Gold SQL generation incomplete."
        )

    print(
        "\nSUCCESS: All 15 Gold SQL files generated."
    )

    print("Dimensions: 7")
    print("Facts: 8")
    print("SQL structural checks: 15/15")
    print("Surrogate key algorithm: SHA-256")


if __name__ == "__main__":
    main()