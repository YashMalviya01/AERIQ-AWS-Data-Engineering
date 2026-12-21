"""Read-only analytical queries for dashboard publication."""

import re

TABLES = frozenset({
    "dim_aircraft",
    "dim_aircraft_type",
    "dim_airports",
    "dim_routes",
    "dim_regions",
    "dim_date",
    "dim_time",
    "fact_aircraft_positions",
    "fact_aircraft_trajectories",
    "fact_regional_traffic",
    "fact_altitude_distribution",
    "fact_speed_distribution",
    "fact_network_statistics",
    "fact_atmospheric_conditions",
    "fact_daily_traffic",
})


def build_queries(database: str, run_id: str) -> dict[str, str]:
    """Build queries pinned to one validated Gold run."""

    if not re.fullmatch(r"aeriq_dev_gold", database):
        raise ValueError("Invalid Gold database")

    if not re.fullmatch(r"[0-9a-f]{32}", run_id):
        raise ValueError("Invalid Gold run ID")

    def table(name):
        if name not in TABLES:
            raise ValueError("Unsupported Gold table")

        return f"{database}.{name}_{run_id}"

    positions = table("fact_aircraft_positions")
    trajectories = table("fact_aircraft_trajectories")
    routes = table("dim_routes")
    airports = table("dim_airports")
    regions = table("dim_regions")
    aircraft = table("dim_aircraft")
    regional = table("fact_regional_traffic")
    daily = table("fact_daily_traffic")
    altitude = table("fact_altitude_distribution")
    speed = table("fact_speed_distribution")
    atmosphere = table("fact_atmospheric_conditions")
    network = table("fact_network_statistics")
    aircraft_types = table("dim_aircraft_type")

    latest = f"""
        WITH ranked AS (
            SELECT *,
                ROW_NUMBER() OVER (
                    PARTITION BY icao24
                    ORDER BY observed_at DESC,
                        snapshot_at DESC,
                        position_key
                ) AS rn
            FROM {positions}
            WHERE entity_type = 'aircraft'
                AND icao24 IS NOT NULL
        )
    """

    return {
        "overview": f"""
            {latest}
            SELECT
                COUNT(*) AS aircraft_observed,
                COUNT_IF(on_ground = FALSE) AS airborne,
                COUNT_IF(on_ground = TRUE) AS grounded,
                COUNT_IF(on_ground IS NULL) AS unknown_status,
                AVG(altitude_ft) FILTER (
                    WHERE on_ground = FALSE
                        AND is_finite(altitude_ft)
                ) AS avg_airborne_altitude_ft,
                AVG(ground_speed_knots) FILTER (
                    WHERE is_finite(ground_speed_knots)
                        AND ground_speed_knots >= 0
                ) AS avg_ground_speed_knots,
                MIN(observed_at) AS earliest_observation,
                MAX(observed_at) AS latest_observation
            FROM ranked
            WHERE rn = 1
        """,

        "aircraft_positions": f"""
            {latest}
            SELECT
                icao24,
                callsign,
                registration,
                aircraft_type,
                region_id,
                observed_at,
                ROUND(latitude, 5) AS latitude,
                ROUND(longitude, 5) AS longitude,
                altitude_ft,
                on_ground,
                ground_speed_knots,
                track_degrees,
                vertical_rate_fpm,
                emergency
            FROM ranked
            WHERE rn = 1
                AND latitude BETWEEN -90 AND 90
                AND longitude BETWEEN -180 AND 180
            ORDER BY observed_at DESC, icao24
            LIMIT 5000
        """,

        "trajectories": f"""
            WITH ranked AS (
                SELECT
                    icao24,
                    observed_at,
                    latitude,
                    longitude,
                    altitude_ft,
                    ROW_NUMBER() OVER (
                        PARTITION BY icao24
                        ORDER BY observed_at DESC,
                            trajectory_key
                    ) AS rn
                FROM {trajectories}
                WHERE latitude BETWEEN -90 AND 90
                    AND longitude BETWEEN -180 AND 180
                    AND icao24 IS NOT NULL
            ),
            selected AS (
                SELECT
                    icao24,
                    observed_at,
                    ROUND(latitude, 5) AS latitude,
                    ROUND(longitude, 5) AS longitude,
                    altitude_ft
                FROM ranked
                WHERE rn <= 100
                ORDER BY observed_at DESC, icao24
                LIMIT 5000
            )
            SELECT *
            FROM selected
            ORDER BY icao24, observed_at
        """,

        "routes": f"""
            SELECT
                departure_code,
                arrival_code,
                code_system,
                departure_airport_name,
                arrival_airport_name,
                ROUND(departure_latitude, 5)
                    AS departure_latitude,
                ROUND(departure_longitude, 5)
                    AS departure_longitude,
                ROUND(arrival_latitude, 5)
                    AS arrival_latitude,
                ROUND(arrival_longitude, 5)
                    AS arrival_longitude,
                sampled_flight_observations,
                unique_aircraft
            FROM {routes}
            WHERE has_resolved_airports
            ORDER BY sampled_flight_observations DESC,
                route_key
            LIMIT 1000
        """,

        "airports": f"""
            SELECT
                airport_id,
                airport_name,
                airport_type,
                iata_code,
                icao_code,
                country_code,
                continent,
                municipality,
                ROUND(latitude, 5) AS latitude,
                ROUND(longitude, 5) AS longitude,
                elevation_ft
            FROM {airports}
            WHERE is_major_airport
                AND NOT is_closed
            ORDER BY airport_id
            LIMIT 1500
        """,

        "aircraft_directory": f"""
            SELECT
                icao24,
                registration,
                aircraft_type,
                first_observed_at,
                last_observed_at,
                source_observations,
                provider_count
            FROM {aircraft}
            ORDER BY last_observed_at DESC, icao24
            LIMIT 3000
        """,

        "aircraft_types": f"""
            SELECT
                COALESCE(aircraft_type, 'UNKNOWN')
                    AS aircraft_type,
                COUNT(*) AS aircraft_count
            FROM {aircraft}
            GROUP BY 1
            ORDER BY aircraft_count DESC, aircraft_type
        """,

        "aircraft_type_catalog": f"""
            SELECT
                aircraft_type,
                type_category
            FROM {aircraft_types}
            ORDER BY aircraft_type
        """,

        "regions": f"""
            SELECT
                region_id,
                region_name,
                city,
                country_code,
                continent,
                center_latitude,
                center_longitude,
                is_monitored
            FROM {regions}
            ORDER BY region_id
        """,

        "regional_traffic": f"""
            SELECT
                region_id,
                snapshot_at,
                total_observations,
                unique_aircraft,
                aircraft_observations,
                airborne_observations,
                ground_aircraft_observations,
                ground_vehicle_observations,
                ground_obstacle_observations,
                unknown_entity_observations,
                avg_airborne_altitude_ft,
                avg_ground_speed_knots
            FROM {regional}
            ORDER BY snapshot_at, region_id
        """,

        "daily_traffic": f"""
            SELECT
                traffic_date,
                region_id,
                snapshots_collected,
                total_observations,
                aircraft_observations,
                unique_aircraft_observed,
                airborne_observations,
                ground_aircraft_observations
            FROM {daily}
            ORDER BY traffic_date, region_id
        """,

        "hourly_traffic": f"""
            SELECT
                date_trunc('hour', snapshot_at) AS traffic_hour,
                region_id,
                COUNT(*) AS aircraft_observations,
                COUNT(DISTINCT icao24) AS unique_aircraft
            FROM {positions}
            WHERE entity_type = 'aircraft'
            GROUP BY 1, 2
            ORDER BY 1, 2
        """,

        "altitude_distribution": f"""
            SELECT
                altitude_band,
                SUM(observation_count) AS observation_count
            FROM {altitude}
            GROUP BY altitude_band
            ORDER BY altitude_band
        """,

        "speed_distribution": f"""
            SELECT
                speed_band,
                SUM(observation_count) AS observation_count
            FROM {speed}
            GROUP BY speed_band
            ORDER BY speed_band
        """,

        "atmospheric_conditions": f"""
            SELECT
                region_id,
                COUNT(*) AS observation_count,
                AVG(wind_speed_knots) AS avg_wind_speed_knots,
                AVG(outside_air_temperature)
                    AS avg_outside_air_temperature,
                AVG(total_air_temperature)
                    AS avg_total_air_temperature
            FROM {atmosphere}
            GROUP BY region_id
            ORDER BY region_id
        """,

        "vertical_movement": f"""
            {latest}
            SELECT
                CASE
                    WHEN on_ground = TRUE THEN 'ground'
                    WHEN on_ground IS NULL THEN 'unknown'
                    WHEN vertical_rate_fpm IS NULL
                        OR NOT is_finite(vertical_rate_fpm)
                        THEN 'unknown'
                    WHEN vertical_rate_fpm > 300
                        THEN 'climbing'
                    WHEN vertical_rate_fpm < -300
                        THEN 'descending'
                    ELSE 'level'
                END AS movement,
                COUNT(*) AS aircraft_count
            FROM ranked
            WHERE rn = 1
            GROUP BY 1
            ORDER BY 1
        """,

        "network_statistics": f"""
            SELECT
                snapshot_at,
                aircraft_count,
                beast_count,
                mlat_count,
                provider
            FROM {network}
            ORDER BY snapshot_at DESC, network_key
            LIMIT 100
        """,

        "coverage": f"""
            SELECT
                (SELECT COUNT(*) FROM {aircraft})
                    AS aircraft_directory_total,
                (SELECT COUNT(*) FROM {airports})
                    AS airport_catalog_total,
                (SELECT COUNT(*) FROM {routes})
                    AS route_total,
                (SELECT COUNT(*) FROM {routes}
                    WHERE has_resolved_airports)
                    AS resolved_route_total,
                (SELECT COUNT(*) FROM {trajectories})
                    AS trajectory_point_total,
                (SELECT COUNT(*) FROM {positions}
                    WHERE entity_type = 'aircraft')
                    AS aircraft_observation_total,
                (SELECT COUNT(*) FROM {regions})
                    AS monitored_regions
        """,
    }
