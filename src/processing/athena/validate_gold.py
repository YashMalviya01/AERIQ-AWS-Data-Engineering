import argparse
import json
import logging

from src.processing.runtime.config import DEFAULT_AWS_PROFILE, OUTPUT_DIR

logger = logging.getLogger(__name__)
import re
from pathlib import Path

from src.processing.athena.query_executor import (
    AthenaQueryExecutor,
)

ROOT = Path(__file__).resolve().parents[3]



PRIMARY_KEYS = {
    "dim_aircraft": "aircraft_key",
    "dim_aircraft_type": "aircraft_type_key",
    "dim_airports": "airport_key",
    "dim_routes": "route_key",
    "dim_regions": "region_key",
    "dim_date": "date_key",
    "dim_time": "time_key",
    "fact_aircraft_positions": "position_key",
    "fact_aircraft_trajectories": "trajectory_key",
    "fact_regional_traffic": "traffic_key",
    "fact_altitude_distribution": "altitude_distribution_key",
    "fact_speed_distribution": "speed_distribution_key",
    "fact_network_statistics": "network_key",
    "fact_atmospheric_conditions": "atmosphere_key",
    "fact_daily_traffic": "daily_traffic_key",
}


BASELINE = {
    "dim_aircraft": 14407,
    "dim_aircraft_type": 408,
    "dim_airports": 86581,
    "dim_routes": 7502,
    "dim_regions": 20,
    "dim_date": 3,
    "dim_time": 1440,
    "fact_aircraft_positions": 10590,
    "fact_aircraft_trajectories": 11383,
    "fact_regional_traffic": 30,
    "fact_altitude_distribution": 172,
    "fact_speed_distribution": 162,
    "fact_network_statistics": 1,
    "fact_atmospheric_conditions": 4322,
    "fact_daily_traffic": 30,
}


RELATIONSHIPS = {
    "dim_aircraft": (
        "aircraft_type",
    ),
    "fact_aircraft_positions": (
        "aircraft",
        "aircraft_type",
        "region",
        "date",
        "time",
    ),
    "fact_aircraft_trajectories": (
        "aircraft",
        "aircraft_type",
        "date",
        "time",
    ),
    "fact_regional_traffic": (
        "region",
        "date",
        "time",
    ),
    "fact_altitude_distribution": (
        "region",
        "date",
        "time",
    ),
    "fact_speed_distribution": (
        "region",
        "date",
        "time",
    ),
    "fact_network_statistics": (
        "date",
        "time",
    ),
    "fact_atmospheric_conditions": (
        "aircraft",
        "region",
        "date",
        "time",
    ),
    "fact_daily_traffic": (
        "region",
        "date",
    ),
}


DIMENSION_LOOKUP = {
    "aircraft": "dim_aircraft",
    "aircraft_type": "dim_aircraft_type",
    "region": "dim_regions",
    "date": "dim_date",
    "time": "dim_time",
}


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--DATA_BUCKET",
        default="aeriq-data-lake-562732751818",
    )

    parser.add_argument(
        "--PROFILE",
        default=DEFAULT_AWS_PROFILE,
    )

    parser.add_argument(
        "--REGION",
        default="ap-southeast-2",
    )

    parser.add_argument(
        "--ENVIRONMENT",
        default="dev",
    )

    parser.add_argument(
        "--VERIFY_BASELINE",
        action="store_true",
    )

    parser.add_argument(
        "--PUBLISH",
        action="store_true",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    metrics = json.loads(
        (
            OUTPUT_DIR / "athena_gold_metrics.json"
        ).read_text()
    )

    if (
        metrics["status"] != "SUCCESS"
        or metrics["tables_created"] != 15
        or metrics["dimensions_created"] != 7
        or metrics["facts_created"] != 8
    ):
        raise RuntimeError(
            "Gold ETL is incomplete."
        )

    run_id = metrics["processing_run_id"]
    silver_run_id = metrics["silver_processing_run_id"]

    for identifier in (run_id, silver_run_id):

        if not re.fullmatch(
            r"[0-9a-f]{32}",
            identifier,
        ):
            raise RuntimeError(
                "Invalid processing run ID."
            )

    database = f"aeriq_{args.ENVIRONMENT}_gold"
    silver_db = f"aeriq_{args.ENVIRONMENT}_silver"

    executor = AthenaQueryExecutor(
        bucket=args.DATA_BUCKET,
        profile=args.PROFILE,
        region=args.REGION,
        environment=args.ENVIRONMENT,
    )

    checks = []
    published = []
    total_bytes = 0
    query_count = 0

    def table(name):

        return f"{database}.{name}_{run_id}"

    def silver(name):

        return (
            f"{silver_db}.{name}_{silver_run_id}"
        )

    def query(sql):

        nonlocal total_bytes, query_count

        result = executor.query(
            sql,
            database=database,
        )

        total_bytes += result["bytes_scanned"]
        query_count += 1

        return result["rows"]

    def scalar(sql):

        return int(query(sql)[0]["value"])

    def check(name, actual, expected):

        passed = actual == expected

        checks.append({
            "check": name,
            "actual": actual,
            "expected": expected,
            "passed": passed,
        })

        logger.info(
            "%s: %s | actual=%s expected=%s",
            "PASS" if passed else "FAIL",
            name,
            actual,
            expected,
        )

    # ======================================
    # 1. PRIMARY KEY AND RECORD VALIDATION
    # ======================================

    for name, primary_key in PRIMARY_KEYS.items():

        row = query(f"""
            SELECT
                COUNT(*) AS records,

                COUNT_IF(
                    {primary_key} IS NULL
                ) AS null_keys,

                COUNT({primary_key})
                    - COUNT(DISTINCT {primary_key})
                    AS duplicate_keys

            FROM {table(name)}
        """)[0]

        records = int(row["records"])

        check(
            f"{name}_record_count",
            records,
            metrics["tables"][name]["records"],
        )

        check(
            f"{name}_null_primary_keys",
            int(row["null_keys"]),
            0,
        )

        check(
            f"{name}_duplicate_primary_keys",
            int(row["duplicate_keys"]),
            0,
        )

        if args.VERIFY_BASELINE:

            check(
                f"{name}_baseline",
                records,
                BASELINE[name],
            )

    # ======================================
    # 2. FOREIGN KEY VALIDATION
    # ======================================

    for source, relationships in RELATIONSHIPS.items():

        joins = []
        expressions = []

        for index, relationship in enumerate(
            relationships
        ):

            dimension = DIMENSION_LOOKUP[relationship]

            foreign_key = f"{relationship}_key"

            alias = f"d{index}"

            joins.append(f"""
                LEFT JOIN {table(dimension)} AS {alias}
                    ON f.{foreign_key}
                        = {alias}.{foreign_key}
            """)

            expressions.append(f"""
                COUNT_IF(
                    f.{foreign_key} IS NULL
                    OR {alias}.{foreign_key} IS NULL
                ) AS orphan_{relationship}
            """)

        columns = ", ".join(expressions)
        join_sql = "\n".join(joins)

        row = query(f"""
            SELECT {columns}
            FROM {table(source)} AS f
            {join_sql}
        """)[0]

        for relationship in relationships:

            check(
                f"{source}_fk_{relationship}",
                int(row[f"orphan_{relationship}"]),
                0,
            )

    # ======================================
    # 3. ROUTE AIRPORT REFERENCES
    # ======================================

    row = query(f"""
        SELECT
            COUNT_IF(
                r.departure_airport_key IS NOT NULL
                AND d.airport_key IS NULL
            ) AS orphan_departures,

            COUNT_IF(
                r.arrival_airport_key IS NOT NULL
                AND a.airport_key IS NULL
            ) AS orphan_arrivals,

            COUNT_IF(
                r.has_resolved_airports IS DISTINCT FROM (
                    r.departure_airport_key IS NOT NULL
                    AND r.arrival_airport_key IS NOT NULL
                )
            ) AS invalid_resolution_flags,

            COUNT_IF(
                r.has_resolved_airports
            ) AS resolved_routes,

            COUNT_IF(
                NOT r.has_resolved_airports
            ) AS unresolved_routes

        FROM {table('dim_routes')} AS r

        LEFT JOIN {table('dim_airports')} AS d
            ON r.departure_airport_key = d.airport_key

        LEFT JOIN {table('dim_airports')} AS a
            ON r.arrival_airport_key = a.airport_key
    """)[0]

    for column in (
        "orphan_departures",
        "orphan_arrivals",
        "invalid_resolution_flags",
    ):

        check(
            f"routes_{column}",
            int(row[column]),
            0,
        )

    route_resolution = {
        "resolved_routes": int(row["resolved_routes"]),
        "unresolved_routes": int(row["unresolved_routes"]),
    }

    # ======================================
    # 4. SILVER TO GOLD RECONCILIATION
    # ======================================

    for fact, source in (
        (
            "fact_aircraft_positions",
            "aircraft_positions",
        ),
        (
            "fact_aircraft_trajectories",
            "aircraft_trajectories",
        ),
        (
            "fact_network_statistics",
            "network_statistics",
        ),
    ):

        row = query(f"""
            SELECT
                (
                    SELECT COUNT(*)
                    FROM {table(fact)}
                ) AS gold_records,

                (
                    SELECT COUNT(*)
                    FROM {silver(source)}
                ) AS silver_records
        """)[0]

        check(
            f"{fact}_silver_reconciliation",
            int(row["gold_records"]),
            int(row["silver_records"]),
        )

    # ======================================
    # 5. AIRCRAFT AND AIRPORT RECONCILIATION
    # ======================================

    unique_aircraft = scalar(f"""
        SELECT COUNT(DISTINCT icao24) AS value
        FROM (
            SELECT icao24
            FROM {silver('aircraft_positions')}

            UNION ALL

            SELECT icao24
            FROM {silver('aircraft_trajectories')}

            UNION ALL

            SELECT icao24
            FROM {silver('flight_routes')}
        )
    """)

    check(
        "aircraft_dimension_reconciliation",
        metrics["tables"]["dim_aircraft"]["records"],
        unique_aircraft,
    )

    unique_airports = scalar(f"""
        SELECT COUNT(DISTINCT airport_id) AS value
        FROM {silver('airports')}
    """)

    check(
        "airport_dimension_reconciliation",
        metrics["tables"]["dim_airports"]["records"],
        unique_airports,
    )

    route_observations = scalar(f"""
        SELECT COUNT(*) AS value
        FROM {silver('flight_routes')}
        WHERE has_complete_route
    """)

    gold_route_observations = scalar(f"""
        SELECT COALESCE(
            SUM(sampled_flight_observations),
            0
        ) AS value
        FROM {table('dim_routes')}
    """)

    check(
        "airlabs_route_reconciliation",
        gold_route_observations,
        route_observations,
    )

    # ======================================
    # 6. TRAFFIC AGGREGATE RECONCILIATION
    # ======================================

    position_count = scalar(f"""
        SELECT COUNT(*) AS value
        FROM {table('fact_aircraft_positions')}
    """)

    aircraft_count = scalar(f"""
        SELECT COUNT(*) AS value
        FROM {table('fact_aircraft_positions')}
        WHERE entity_type = 'aircraft'
    """)

    for fact in (
        "fact_regional_traffic",
        "fact_daily_traffic",
    ):

        row = query(f"""
            SELECT
                COALESCE(
                    SUM(total_observations), 0
                ) AS observations,

                COALESCE(
                    SUM(aircraft_observations), 0
                ) AS aircraft

            FROM {table(fact)}
        """)[0]

        check(
            f"{fact}_observation_reconciliation",
            int(row["observations"]),
            position_count,
        )

        check(
            f"{fact}_aircraft_reconciliation",
            int(row["aircraft"]),
            aircraft_count,
        )

    for fact in (
        "fact_altitude_distribution",
        "fact_speed_distribution",
    ):

        observations = scalar(f"""
            SELECT COALESCE(
                SUM(observation_count), 0
            ) AS value
            FROM {table(fact)}
        """)

        check(
            f"{fact}_reconciliation",
            observations,
            aircraft_count,
        )

    # ======================================
    # 7. DOMAIN QUALITY
    # ======================================

    domain_checks = {
        "dim_regions": """
            region_id IS NULL
            OR region_name IS NULL
            OR center_latitude IS NULL
            OR center_longitude IS NULL
            OR NOT is_finite(center_latitude)
            OR NOT is_finite(center_longitude)
            OR center_latitude NOT BETWEEN -90 AND 90
            OR center_longitude NOT BETWEEN -180 AND 180
        """,

        "dim_airports": """
            airport_id IS NULL
            OR airport_id <= 0
            OR latitude IS NULL
            OR longitude IS NULL
            OR NOT is_finite(latitude)
            OR NOT is_finite(longitude)
            OR latitude NOT BETWEEN -90 AND 90
            OR longitude NOT BETWEEN -180 AND 180
        """,

        "dim_date": """
            calendar_date IS NULL
            OR date_key IS DISTINCT FROM CAST(
                date_format(
                    CAST(calendar_date AS TIMESTAMP),
                    '%Y%m%d'
                ) AS INTEGER
            )
        """,

        "dim_time": """
            hour_of_day IS NULL
            OR minute_of_hour IS NULL
            OR hour_of_day NOT BETWEEN 0 AND 23
            OR minute_of_hour NOT BETWEEN 0 AND 59
            OR minute_of_day NOT BETWEEN 0 AND 1439
            OR time_key IS DISTINCT FROM (
                hour_of_day * 100 + minute_of_hour
            )
        """,

        "fact_regional_traffic": """
            total_observations <= 0
            OR unique_entities > total_observations
            OR unique_aircraft > aircraft_observations
            OR airborne_observations
                + ground_aircraft_observations
                > aircraft_observations
            OR aircraft_observations
                + ground_vehicle_observations
                + ground_obstacle_observations
                + unknown_entity_observations
                <> total_observations
        """,

        "fact_altitude_distribution": """
            observation_count <= 0
            OR unique_aircraft > observation_count
            OR altitude_band IS NULL
            OR altitude_band NOT IN (
                'ground',
                'unknown',
                'below_10000',
                '10000_19999',
                '20000_29999',
                '30000_39999',
                '40000_plus'
            )
        """,

        "fact_speed_distribution": """
            observation_count <= 0
            OR unique_aircraft > observation_count
            OR speed_band IS NULL
            OR speed_band NOT IN (
                'unknown',
                'below_100',
                '100_249',
                '250_399',
                '400_499',
                '500_plus'
            )
        """,

        "fact_network_statistics": """
            aircraft_count IS NULL
            OR beast_count IS NULL
            OR mlat_count IS NULL
            OR aircraft_count < 0
            OR beast_count < 0
            OR mlat_count < 0
        """,

        "fact_atmospheric_conditions": """
            (
                wind_direction IS NULL
                AND wind_speed_knots IS NULL
                AND outside_air_temperature IS NULL
                AND total_air_temperature IS NULL
            )
            OR wind_direction NOT BETWEEN 0 AND 360
            OR wind_speed_knots < 0
        """,

        "fact_daily_traffic": """
            snapshots_collected <= 0
            OR total_observations <= 0
            OR aircraft_observations > total_observations
            OR unique_aircraft_observed > aircraft_observations
            OR first_snapshot_at > last_snapshot_at
            OR measurement_scope IS DISTINCT FROM
                'sampled_regional_traffic'
        """,
    }

    for name, condition in domain_checks.items():

        invalid = scalar(f"""
            SELECT COUNT(*) AS value
            FROM {table(name)}
            WHERE {condition}
        """)

        check(
            f"{name}_domain_quality",
            invalid,
            0,
        )

    # ======================================
    # 8. FINAL VALIDATION SUMMARY
    # ======================================

    failed = sum(
        not item["passed"]
        for item in checks
    )

    summary = {
        "status": (
            "SUCCESS" if failed == 0 else "FAILED"
        ),
        "processing_run_id": run_id,
        "silver_processing_run_id": silver_run_id,
        "tables_validated": len(PRIMARY_KEYS),
        "dimensions_validated": 7,
        "facts_validated": 8,
        "checks_executed": len(checks),
        "checks_passed": len(checks) - failed,
        "checks_failed": failed,
        "queries_executed": query_count,
        "total_bytes_scanned": total_bytes,
        "total_mib_scanned": round(
            total_bytes / 1024**2, 4
        ),
        "route_resolution": route_resolution,
        "airlabs_enabled": True,
        "publication_status": "NOT_REQUESTED",
        "published_views": published,
        "checks": checks,
    }

    output = (
        OUTPUT_DIR / "athena_gold_validation.json"
    )

    def save():

        output.write_text(
            json.dumps(summary, indent=4)
        )

    save()

    # ======================================
    # 9. CANONICAL GOLD PUBLICATION
    # ======================================

    if args.PUBLISH and failed == 0:

        summary["publication_status"] = "RUNNING"

        save()

        try:

            for name in PRIMARY_KEYS:

                view = f"{database}.{name}"

                executor.execute(
                    f"""
                    CREATE OR REPLACE VIEW {view} AS
                    SELECT *
                    FROM {table(name)}
                    """,
                    database=database,
                )

                published.append(view)

                save()

                logger.info(
                    "PUBLISHED: %s",
                    view,
                )

            summary["publication_status"] = "SUCCESS"

        except Exception as exc:

            summary["status"] = "FAILED"
            summary["publication_status"] = "FAILED"
            summary["publication_error"] = str(exc)

            logger.exception(
                "Gold publication failed."
            )

        finally:

            save()

    elif args.PUBLISH:

        summary["publication_status"] = "BLOCKED"

        save()

    print("\nFINAL GOLD VALIDATION SUMMARY")

    print(json.dumps({
        key: value
        for key, value in summary.items()
        if key != "checks"
    }, indent=4))

    print(
        f"\nReport: {output}"
    )

    if summary["status"] != "SUCCESS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()