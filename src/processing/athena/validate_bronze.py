import argparse
import json
import logging

from src.processing.athena.query_executor import (
    AthenaQueryExecutor,
)
from src.processing.runtime.config import OUTPUT_DIR

logger = logging.getLogger(__name__)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--DATA_BUCKET", required=True)
    parser.add_argument("--PROFILE", default=None)
    parser.add_argument("--REGION", default="ap-southeast-2")
    parser.add_argument("--ENVIRONMENT", default="dev")
    parser.add_argument(
        "--VERIFY_BASELINE",
        action="store_true",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    executor = AthenaQueryExecutor(
        bucket=args.DATA_BUCKET,
        profile=args.PROFILE,
        region=args.REGION,
        environment=args.ENVIRONMENT,
    )

    database = f"aeriq_{args.ENVIRONMENT}_bronze"

    datasets = (
        "aircraft_positions",
        "aircraft_trajectories",
        "airports",
        "flight_routes",
        "network_statistics",
    )

    baseline = {
        "aircraft_positions": (30, 10616),
        "aircraft_trajectories": (10, 11383),
        "airports": (1, 86581),
        "flight_routes": (1, 9842),
        "network_statistics": (1, 1),
    }

    queries = {
        "source_inventory": f"""
            SELECT
                dataset,
                COUNT(*) AS source_objects,
                COUNT(DISTINCT source_file) AS unique_files,
                SUM(size_bytes) AS total_bytes
            FROM {database}.source_inventory
            GROUP BY dataset
            ORDER BY dataset
        """,
    }

    for dataset in datasets:

        source = (
            '"$path"'
            if dataset == "airports"
            else "source_file"
        )

        queries[dataset] = f"""
            SELECT
                COUNT(DISTINCT {source}) AS source_objects,
                COUNT(*) AS raw_records
            FROM {database}.{dataset}
        """

        queries[f"{dataset}_lineage"] = f"""
            WITH inventory AS (
                SELECT DISTINCT source_file
                FROM {database}.source_inventory
                WHERE dataset = '{dataset}'
            )
            SELECT
                COUNT(*) AS raw_records,
                COUNT_IF(i.source_file IS NOT NULL)
                    AS matched_records,
                COUNT_IF(i.source_file IS NULL)
                    AS missing_lineage
            FROM {database}.{dataset} AS d
            LEFT JOIN inventory AS i
                ON d.{source} = i.source_file
        """

    queries["positions_nested_fields"] = f"""
        SELECT
            hex AS icao24,
            alt_baro AS altitude,
            TRY_CAST(lat AS DOUBLE) AS latitude,
            TRY_CAST(lon AS DOUBLE) AS longitude,
            TRY_CAST(seen_pos AS DOUBLE) AS position_age,
            TRY_CAST(snapshot_epoch AS DOUBLE)
                AS snapshot_epoch,
            source_file
        FROM {database}.aircraft_positions
        WHERE hex IS NOT NULL
        LIMIT 5
    """

    queries["trajectory_fields"] = f"""
        SELECT
            icao24,
            TRY_CAST(base_timestamp AS DOUBLE)
                AS base_timestamp,
            TRY_CAST(offset_seconds AS DOUBLE)
                AS offset_seconds,
            TRY_CAST(latitude AS DOUBLE) AS latitude,
            TRY_CAST(longitude AS DOUBLE) AS longitude,
            altitude_raw,
            source_file
        FROM {database}.aircraft_trajectories
        LIMIT 5
    """

    queries["airport_quality"] = f"""
        SELECT
            COUNT(*) AS raw_records,
            COUNT(DISTINCT id) AS unique_airports,
            COUNT_IF(
                TRY_CAST(latitude_deg AS DOUBLE)
                    BETWEEN -90 AND 90
                AND TRY_CAST(longitude_deg AS DOUBLE)
                    BETWEEN -180 AND 180
            ) AS valid_coordinates
        FROM {database}.airports
    """

    queries["network_fields"] = f"""
        SELECT
            TRY_CAST(aircraft_count AS BIGINT)
                AS aircraft_count,
            TRY_CAST(beast_count AS BIGINT)
                AS beast_count,
            TRY_CAST(mlat_count AS BIGINT)
                AS mlat_count,
            source_file
        FROM {database}.network_statistics
        LIMIT 5
    """

    queries["flight_route_fields"] = f"""
        SELECT
            hex AS icao24,
            flight_icao,
            flight_iata,
            dep_icao,
            arr_icao,
            TRY_CAST(lat AS DOUBLE) AS latitude,
            TRY_CAST(lng AS DOUBLE) AS longitude,
            status,
            source_file
        FROM {database}.flight_routes
        LIMIT 5
    """

    results = {}
    total_bytes = 0
    succeeded = 0
    failed = 0

    for name, sql in queries.items():

        logger.info("Validating: %s", name)

        try:

            result = executor.query(
                sql,
                database=database,
            )

            results[name] = result
            total_bytes += result["bytes_scanned"]
            succeeded += 1

            logger.info(
                "Query succeeded: %s",
                name,
            )

        except Exception as exc:
            logger.exception("Athena operation failed.")

            results[name] = {
                "status": "FAILED",
                "error": str(exc),
            }

            failed += 1

            logger.error(
                "Validation failed for %s: %s",
                name,
                exc,
            )

    checks = []

    def add_check(name, actual, expected):

        checks.append({
            "check": name,
            "actual": actual,
            "expected": expected,
            "passed": actual == expected,
        })

    inventory_counts = {}

    if results["source_inventory"]["status"] == "SUCCEEDED":

        for row in results["source_inventory"]["rows"]:

            dataset = row["dataset"]

            inventory_counts[dataset] = int(
                row["source_objects"]
            )

            add_check(
                f"{dataset}_inventory_uniqueness",
                int(row["unique_files"]),
                int(row["source_objects"]),
            )

    total_records = 0
    total_objects = 0

    for dataset in datasets:

        result = results[dataset]

        if result["status"] != "SUCCEEDED":
            continue

        row = result["rows"][0]

        objects = int(row["source_objects"])
        records = int(row["raw_records"])

        total_records += records
        total_objects += objects

        add_check(
            f"{dataset}_source_coverage",
            objects,
            inventory_counts.get(dataset),
        )

        if args.VERIFY_BASELINE:

            expected_objects, expected_records = baseline[
                dataset
            ]

            add_check(
                f"{dataset}_baseline_objects",
                objects,
                expected_objects,
            )

            add_check(
                f"{dataset}_baseline_records",
                records,
                expected_records,
            )

        lineage = results[f"{dataset}_lineage"]

        if lineage["status"] == "SUCCEEDED":

            lineage_row = lineage["rows"][0]

            add_check(
                f"{dataset}_missing_lineage",
                int(lineage_row["missing_lineage"]),
                0,
            )

            add_check(
                f"{dataset}_matched_records",
                int(lineage_row["matched_records"]),
                records,
            )

    for name in (
        "positions_nested_fields",
        "trajectory_fields",
        "network_fields",
        "flight_route_fields",
    ):

        result = results[name]

        if result["status"] == "SUCCEEDED":

            add_check(
                f"{name}_nonempty",
                bool(result["rows"]),
                True,
            )

    if results["airport_quality"]["status"] == "SUCCEEDED":

        row = results["airport_quality"]["rows"][0]

        add_check(
            "airport_unique_ids",
            int(row["unique_airports"]),
            int(row["raw_records"]),
        )

        add_check(
            "airport_valid_coordinates",
            int(row["valid_coordinates"]),
            int(row["raw_records"]),
        )

    if args.VERIFY_BASELINE:

        add_check(
            "total_baseline_source_objects",
            total_objects,
            43,
        )

        add_check(
            "total_baseline_raw_records",
            total_records,
            118423,
        )

    checks_passed = sum(
        check["passed"]
        for check in checks
    )

    checks_failed = len(checks) - checks_passed

    summary = {
        "status": (
            "SUCCESS"
            if failed == 0 and checks_failed == 0
            else "FAILED"
        ),
        "airlabs_enabled": True,
        "baseline_verification": args.VERIFY_BASELINE,
        "datasets": len(datasets),
        "total_source_objects": total_objects,
        "total_raw_records": total_records,
        "queries_executed": len(queries),
        "queries_succeeded": succeeded,
        "queries_failed": failed,
        "checks_executed": len(checks),
        "checks_passed": checks_passed,
        "checks_failed": checks_failed,
        "total_successful_bytes_scanned": total_bytes,
        "checks": checks,
        "results": results,
    }

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output = OUTPUT_DIR / "athena_bronze_validation.json"

    output.write_text(
        json.dumps(summary, indent=4)
    )

    print(json.dumps(summary, indent=4))

    logger.info("Validation report saved: %s", output)

    if summary["status"] != "SUCCESS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()