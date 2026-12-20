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



BASELINE = {
    "aircraft_positions": 10590,
    "aircraft_trajectories": 11383,
    "airports": 86581,
    "flight_routes": 9842,
    "network_statistics": 1,
}


KEYS = {
    "aircraft_positions": (
        "observation_id",
        "region_id",
    ),
    "aircraft_trajectories": (
        "trajectory_point_id",
    ),
    "airports": (
        "airport_id",
        "ingestion_date",
    ),
    "flight_routes": (
        "flight_observation_id",
    ),
    "network_statistics": (
        "snapshot_id",
    ),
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

    metrics_path = (
        OUTPUT_DIR / "athena_silver_metrics.json"
    )

    metrics = json.loads(metrics_path.read_text())

    if metrics["status"] != "SUCCESS":
        raise RuntimeError("Silver ETL did not succeed.")

    run_id = metrics["processing_run_id"]

    if not re.fullmatch(r"[0-9a-f]{32}", run_id):
        raise RuntimeError("Invalid processing run ID.")

    database = f"aeriq_{args.ENVIRONMENT}_silver"
    bronze = f"aeriq_{args.ENVIRONMENT}_bronze"

    executor = AthenaQueryExecutor(
        bucket=args.DATA_BUCKET,
        profile=args.PROFILE,
        region=args.REGION,
        environment=args.ENVIRONMENT,
    )

    checks = []
    published = []
    total_bytes = 0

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

    def query(sql):

        nonlocal total_bytes

        result = executor.query(
            sql,
            database=database,
        )

        total_bytes += result["bytes_scanned"]

        return result["rows"]

    def scalar(sql):

        rows = query(sql)

        return int(rows[0]["value"])

    total_valid = 0
    total_rejected = 0

    for dataset, keys in KEYS.items():

        table = f"{database}.{dataset}_{run_id}"

        logger.info("Validating: %s", dataset)

        key_columns = ", ".join(keys)

        null_keys = " OR ".join(
            f"{key} IS NULL"
            for key in keys
        )

        row = query(f"""
            SELECT
                COUNT(*) AS records,

                COUNT_IF(
                    {null_keys}
                ) AS null_keys,

                COUNT_IF(
                    source_file IS NULL
                    OR run_id IS NULL
                    OR provider IS NULL
                    OR ingested_at IS NULL
                    OR ingestion_date IS NULL
                ) AS missing_lineage,

                COUNT_IF(
                    rejection_reason IS NOT NULL
                ) AS invalid_records,

                COUNT_IF(
                    dedup_rank IS NULL
                    OR dedup_rank <> 1
                ) AS invalid_rank

            FROM {table}
        """)[0]

        records = int(row["records"])

        total_valid += records

        check(
            f"{dataset}_record_count",
            records,
            metrics["datasets"][dataset]["valid_records"],
        )

        check(
            f"{dataset}_null_keys",
            int(row["null_keys"]),
            0,
        )

        check(
            f"{dataset}_missing_lineage",
            int(row["missing_lineage"]),
            0,
        )

        check(
            f"{dataset}_invalid_records",
            int(row["invalid_records"]),
            0,
        )

        check(
            f"{dataset}_invalid_rank",
            int(row["invalid_rank"]),
            0,
        )

        duplicates = scalar(f"""
            SELECT COUNT(*) AS value
            FROM (
                SELECT {key_columns}
                FROM {table}
                GROUP BY {key_columns}
                HAVING COUNT(*) > 1
            )
        """)

        check(
            f"{dataset}_duplicate_keys",
            duplicates,
            0,
        )

        missing_source = scalar(f"""
            SELECT COUNT(*) AS value
            FROM {table} AS s
            LEFT JOIN {bronze}.source_inventory AS i
                ON s.source_file = i.source_file
                AND i.dataset = '{dataset}'
            WHERE i.source_file IS NULL
        """)

        check(
            f"{dataset}_source_inventory_match",
            missing_source,
            0,
        )

        if args.VERIFY_BASELINE:

            check(
                f"{dataset}_baseline",
                records,
                BASELINE[dataset],
            )

        if dataset in (
            "aircraft_positions",
            "aircraft_trajectories",
            "flight_routes",
        ):

            invalid_icao = scalar(f"""
                SELECT COUNT(*) AS value
                FROM {table}
                WHERE icao24 IS NULL
                    OR NOT regexp_like(
                        icao24,
                        '^[0-9a-f]{{6}}$'
                    )
            """)

            check(
                f"{dataset}_invalid_icao24",
                invalid_icao,
                0,
            )

            invalid_timestamp = scalar(f"""
                SELECT COUNT(*) AS value
                FROM {table}
                WHERE observed_at IS NULL
                    OR observed_at <
                        TIMESTAMP '2000-01-01 00:00:00'
                    OR observed_at >
                        TIMESTAMP '2100-01-01 00:00:00'
            """)

            check(
                f"{dataset}_invalid_timestamp",
                invalid_timestamp,
                0,
            )

        if dataset in (
            "aircraft_positions",
            "aircraft_trajectories",
            "airports",
        ):

            invalid_coordinates = scalar(f"""
                SELECT COUNT(*) AS value
                FROM {table}
                WHERE latitude IS NULL
                    OR longitude IS NULL
                    OR NOT is_finite(latitude)
                    OR NOT is_finite(longitude)
                    OR latitude NOT BETWEEN -90 AND 90
                    OR longitude NOT BETWEEN -180 AND 180
            """)

            check(
                f"{dataset}_invalid_coordinates",
                invalid_coordinates,
                0,
            )

        if dataset == "aircraft_positions":

            invalid_position_age = scalar(f"""
                SELECT COUNT(*) AS value
                FROM {table}
                WHERE position_age_seconds IS NULL
                    OR NOT is_finite(position_age_seconds)
                    OR position_age_seconds
                        NOT BETWEEN 0 AND 86400
                    OR snapshot_at IS NULL
                    OR observed_at > snapshot_at
                    OR region_id IS NULL
            """)

            check(
                "positions_temporal_quality",
                invalid_position_age,
                0,
            )

        if dataset == "aircraft_trajectories":

            invalid_offsets = scalar(f"""
                SELECT COUNT(*) AS value
                FROM {table}
                WHERE offset_seconds IS NULL
                    OR NOT is_finite(offset_seconds)
                    OR offset_seconds
                        NOT BETWEEN 0 AND 604800
                    OR observed_at >
                        ingested_at + INTERVAL '5' MINUTE
            """)

            check(
                "trajectory_temporal_quality",
                invalid_offsets,
                0,
            )

        if dataset == "network_statistics":

            invalid_counts = scalar(f"""
                SELECT COUNT(*) AS value
                FROM {table}
                WHERE aircraft_count IS NULL
                    OR beast_count IS NULL
                    OR mlat_count IS NULL
                    OR aircraft_count < 0
                    OR beast_count < 0
                    OR mlat_count < 0
                    OR snapshot_at IS NULL
            """)

            check(
                "network_count_quality",
                invalid_counts,
                0,
            )

        if dataset == "flight_routes":

            invalid_flags = scalar(f"""
                SELECT COUNT(*) AS value
                FROM {table}
                WHERE
                    has_icao_route IS DISTINCT FROM (
                        departure_icao IS NOT NULL
                        AND arrival_icao IS NOT NULL
                    )
                    OR has_iata_route IS DISTINCT FROM (
                        departure_iata IS NOT NULL
                        AND arrival_iata IS NOT NULL
                    )
                    OR has_complete_route IS DISTINCT FROM (
                        has_icao_route OR has_iata_route
                    )
                    OR is_en_route IS DISTINCT FROM (
                        flight_status = 'en-route'
                    )
                    OR has_valid_coordinates IS DISTINCT FROM (
                        latitude IS NOT NULL
                        AND longitude IS NOT NULL
                        AND is_finite(latitude)
                        AND is_finite(longitude)
                        AND latitude BETWEEN -90 AND 90
                        AND longitude BETWEEN -180 AND 180
                    )
                    OR flight_status IS NULL
                    OR flight_status NOT IN (
                        'en-route',
                        'landed',
                        'scheduled'
                    )
            """)

            check(
                "flight_route_flag_consistency",
                invalid_flags,
                0,
            )

        quarantine = metrics["datasets"][dataset].get(
            "quarantine_table"
        )

        rejected = 0

        if quarantine:

            expected_table = (
                f"{database}.quarantine_{dataset}_{run_id}"
            )

            if quarantine != expected_table:
                raise RuntimeError(
                    "Unexpected quarantine table name."
                )

            rejected = scalar(f"""
                SELECT COUNT(*) AS value
                FROM {quarantine}
            """)

            invalid_quarantine = scalar(f"""
                SELECT COUNT(*) AS value
                FROM {quarantine}
                WHERE rejection_reason IS NULL
            """)

            check(
                f"{dataset}_quarantine_quality",
                invalid_quarantine,
                0,
            )

            if (
                args.VERIFY_BASELINE
                and dataset == "aircraft_positions"
            ):

                invalid_reasons = scalar(f"""
                    SELECT COUNT(*) AS value
                    FROM {quarantine}
                    WHERE rejection_reason IS DISTINCT FROM
                        'invalid_icao24'
                """)

                check(
                    "positions_quarantine_reason",
                    invalid_reasons,
                    0,
                )

        total_rejected += rejected

        check(
            f"{dataset}_quarantine_count",
            rejected,
            metrics["datasets"][dataset]["rejected_records"],
        )

        bronze_count = scalar(f"""
            SELECT COUNT(*) AS value
            FROM {bronze}.{dataset}
        """)

        check(
            f"{dataset}_bronze_reconciliation",
            records
            + rejected
            + metrics["datasets"][dataset]["duplicates_removed"],
            bronze_count,
        )

    check(
        "total_valid_records",
        total_valid,
        metrics["total_valid_records"],
    )

    check(
        "total_rejected_records",
        total_rejected,
        metrics["total_rejected_records"],
    )

    if args.VERIFY_BASELINE:

        check("baseline_valid", total_valid, 118397)
        check("baseline_rejected", total_rejected, 26)

        check(
            "baseline_duplicates",
            metrics["total_duplicates_removed"],
            0,
        )

    failed = sum(
        not item["passed"]
        for item in checks
    )

    summary = {
        "status": "SUCCESS" if failed == 0 else "FAILED",
        "processing_run_id": run_id,
        "airlabs_enabled": True,
        "checks_executed": len(checks),
        "checks_passed": len(checks) - failed,
        "checks_failed": failed,
        "total_valid_records": total_valid,
        "total_rejected_records": total_rejected,
        "total_bytes_scanned": total_bytes,
        "publication_status": "NOT_REQUESTED",
        "published_views": published,
        "checks": checks,
    }

    output = (
        OUTPUT_DIR / "athena_silver_validation.json"
    )

    output.write_text(
        json.dumps(summary, indent=4)
    )

    if args.PUBLISH and failed == 0:

        summary["publication_status"] = "RUNNING"

        try:

            for dataset in KEYS:

                view = f"{database}.{dataset}"

                table = (
                    f"{database}.{dataset}_{run_id}"
                )

                executor.execute(
                    f"""
                    CREATE OR REPLACE VIEW {view} AS
                    SELECT *
                    FROM {table}
                    """,
                    database=database,
                )

                published.append(view)

                logger.info("PUBLISHED: %s", view)

            summary["publication_status"] = "SUCCESS"

        except Exception as exc:
            logger.exception("Athena operation failed.")

            summary["status"] = "FAILED"
            summary["publication_status"] = "FAILED"
            summary["publication_error"] = str(exc)

        finally:

            output.write_text(
                json.dumps(summary, indent=4)
            )

    elif args.PUBLISH:

        summary["publication_status"] = "BLOCKED"

        output.write_text(
            json.dumps(summary, indent=4)
        )

    print(json.dumps({
        key: value
        for key, value in summary.items()
        if key != "checks"
    }, indent=4))

    if summary["status"] != "SUCCESS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()