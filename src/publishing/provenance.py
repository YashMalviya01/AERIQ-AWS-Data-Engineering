"""Reconstruct public relations before any ranking, merging, or aggregation.

Gold dimensions and aggregated facts have lost provider lineage. Never filter
those after aggregation: use row-level facts and the pinned Silver route/airport
inputs instead. Private Gold outputs are left unchanged.
"""
import re


def public_relations(database, run_id, permitted, silver_run_id, airlabs_scopes=frozenset()):
    if not re.fullmatch(r"[0-9a-f]{32}", silver_run_id):
        raise ValueError("Invalid Silver processing run ID")
    if set(permitted) - {"adsb", "airlabs", "ourairports"}:
        raise ValueError("Unknown public provider")
    if set(airlabs_scopes) - {"routes", "aircraft_enrichment"}:
        raise ValueError("Unknown AirLabs publication scope")

    def predicate(providers):
        selected = sorted(set(providers) & set(permitted))
        return "provider IN (" + ", ".join(f"'{p}'" for p in selected) + ")" if selected else "FALSE"

    def gold(name, providers):
        return f"(SELECT * FROM {database}.{name}_{run_id} WHERE {predicate(providers)})"

    silver = database.removesuffix("_gold") + "_silver"
    raw_airports = f"(SELECT * FROM {silver}.airports_{silver_run_id} WHERE {predicate({'ourairports'})})"
    def airlabs_input(scope):
        condition = predicate({'airlabs'}) if scope in airlabs_scopes else "FALSE"
        return f"(SELECT * FROM {silver}.flight_routes_{silver_run_id} WHERE {condition})"

    raw_routes = airlabs_input("routes")
    enrichment = airlabs_input("aircraft_enrichment")
    positions = gold("fact_aircraft_positions", {"adsb"})
    trajectories = gold("fact_aircraft_trajectories", {"adsb"})
    # Filtering happens before max_by and counts, including shared ICAO identities.
    aircraft = f"""(SELECT icao24,
        max_by(registration, observed_at) FILTER (WHERE registration IS NOT NULL) AS registration,
        max_by(aircraft_type, observed_at) FILTER (WHERE aircraft_type IS NOT NULL) AS aircraft_type,
        MIN(observed_at) AS first_observed_at, MAX(observed_at) AS last_observed_at,
        COUNT(*) AS source_observations, COUNT(DISTINCT provider) AS provider_count
        FROM (
            SELECT icao24, registration, aircraft_type, observed_at, provider FROM {positions}
            UNION ALL
            SELECT icao24, registration, aircraft_type, observed_at, provider FROM {trajectories}
            UNION ALL
            SELECT icao24, registration, aircraft_type, observed_at, provider FROM {enrichment}
        ) WHERE icao24 IS NOT NULL GROUP BY icao24)"""
    airports = f"""(SELECT * FROM (SELECT *, ROW_NUMBER() OVER (
        PARTITION BY airport_id ORDER BY ingested_at DESC, source_file) AS public_rank
        FROM {raw_airports}) WHERE public_rank = 1)"""
    routes = f"""(WITH public_routes AS (
        SELECT CASE WHEN has_icao_route THEN 'ICAO' ELSE 'IATA' END AS code_system,
            CASE WHEN has_icao_route THEN departure_icao ELSE departure_iata END AS departure_code,
            CASE WHEN has_icao_route THEN arrival_icao ELSE arrival_iata END AS arrival_code,
            COUNT(*) AS sampled_flight_observations, COUNT(DISTINCT icao24) AS unique_aircraft
        FROM {raw_routes} WHERE has_complete_route GROUP BY 1, 2, 3
    ), codes AS (
        SELECT 'ICAO' AS code_system, icao_code AS code, airport_id, airport_name, latitude, longitude, ingested_at
        FROM {airports} WHERE icao_code IS NOT NULL AND NOT is_closed
        UNION ALL
        SELECT 'IATA', iata_code, airport_id, airport_name, latitude, longitude, ingested_at
        FROM {airports} WHERE iata_code IS NOT NULL AND NOT is_closed
    ), ranked AS (
        SELECT *, ROW_NUMBER() OVER (PARTITION BY code_system, code ORDER BY ingested_at DESC, airport_id) AS code_rank FROM codes
    ) SELECT r.*, CONCAT(r.code_system, ':', r.departure_code, ':', r.arrival_code) AS route_key,
        d.airport_name AS departure_airport_name, a.airport_name AS arrival_airport_name,
        d.latitude AS departure_latitude, d.longitude AS departure_longitude,
        a.latitude AS arrival_latitude, a.longitude AS arrival_longitude,
        d.airport_id IS NOT NULL AND a.airport_id IS NOT NULL AS has_resolved_airports
    FROM public_routes r
    LEFT JOIN ranked d ON r.code_system = d.code_system AND r.departure_code = d.code AND d.code_rank = 1
    LEFT JOIN ranked a ON r.code_system = a.code_system AND r.arrival_code = a.code AND a.code_rank = 1)"""
    # Airport-derived region names/coordinates must not bypass airport permission.
    from src.ingestion.producer.regions import REGIONS
    region_values = ",".join("('" + r["code"] + "')" for r in REGIONS)
    regions = f"""(WITH configured(region_id) AS (VALUES {region_values}), ranked AS (
        SELECT *, ROW_NUMBER() OVER (PARTITION BY iata_code ORDER BY
        CASE WHEN airport_type = 'large_airport' THEN 0 ELSE 1 END, ingested_at DESC, airport_id) AS region_rank
        FROM {airports} WHERE iata_code IS NOT NULL AND NOT is_closed
    ) SELECT c.region_id, a.airport_name AS region_name, a.municipality AS city,
        a.country_code, a.continent, a.latitude AS center_latitude, a.longitude AS center_longitude,
        TRUE AS is_monitored FROM configured c JOIN ranked a ON c.region_id = a.iata_code AND a.region_rank = 1)"""
    return {
        "positions": positions, "trajectories": trajectories, "aircraft": aircraft,
        "airports": airports, "routes": routes, "regions": regions,
        "network": gold("fact_network_statistics", {"adsb"}),
        "atmosphere": gold("fact_atmospheric_conditions", {"adsb"}),
    }
