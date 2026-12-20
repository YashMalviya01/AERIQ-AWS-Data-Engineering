import logging

from src.processing.runtime.config import DEFAULT_AWS_PROFILE, OUTPUT_DIR, SQL_ROOT

logger = logging.getLogger(__name__)
import argparse
import json
from pathlib import Path

from src.processing.athena.query_executor import (
    AthenaQueryExecutor,
)

ROOT = Path(__file__).resolve().parents[2]

SQL_DIR = SQL_ROOT / "silver"




BASELINE = {
    "aircraft_positions": {
        "valid": 10590,
        "rejected": 26,
    },
    "aircraft_trajectories": {
        "valid": 11383,
        "rejected": 0,
    },
    "airports": {
        "valid": 86581,
        "rejected": 0,
    },
    "flight_routes": {
        "valid": 9842,
        "rejected": 0,
    },
    "network_statistics": {
        "valid": 1,
        "rejected": 0,
    },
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

    args = parser.parse_args()

    database = f"aeriq_{args.ENVIRONMENT}_bronze"

    transformations = {}

    # Validate every SQL file before contacting AWS.

    for dataset in BASELINE:

        path = SQL_DIR / f"{dataset}.sql"

        if not path.exists():
            raise SystemExit(
                f"ERROR: Missing SQL file: {path}"
            )

        sql = path.read_text(
            encoding="utf-8"
        ).strip().rstrip(";")

        if not sql:
            raise SystemExit(
                f"ERROR: Empty SQL file: {path}"
            )

        transformations[dataset] = sql.replace("{bronze}", database)

    print("PASS: All five SQL files are populated.")

    executor = AthenaQueryExecutor(
        bucket=args.DATA_BUCKET,
        profile=args.PROFILE,
        region=args.REGION,
        environment=args.ENVIRONMENT,
    )

    results = {}

    total_valid = 0
    total_rejected = 0
    total_bytes = 0
    failures = 0

    for dataset, transformation in transformations.items():

        print(
            f"\nVALIDATING: {dataset}",
            flush=True,
        )

        sql = f"""
            SELECT
                COALESCE(
                    rejection_reason,
                    'VALID'
                ) AS status,

                COUNT(*) AS records

            FROM (
                {transformation}
            ) AS transformed

            GROUP BY 1
            ORDER BY 1
        """

        try:

            result = executor.query(
                sql,
                database=database,
            )

            rows = result["rows"]

            counts = {
                row["status"]: int(row["records"])
                for row in rows
            }

            valid = counts.get("VALID", 0)

            rejected = sum(
                count
                for status, count in counts.items()
                if status != "VALID"
            )

            total_valid += valid
            total_rejected += rejected
            total_bytes += result["bytes_scanned"]

            actual = {
                "valid": valid,
                "rejected": rejected,
            }

            baseline_passed = (
                actual == BASELINE[dataset]
                if args.VERIFY_BASELINE
                else None
            )

            status = (
                "FAILED"
                if baseline_passed is False
                else "SUCCESS"
            )

            if baseline_passed is False:
                failures += 1

            results[dataset] = {
                "status": status,
                "valid_records": valid,
                "rejected_records": rejected,
                "total_records": valid + rejected,
                "baseline_passed": baseline_passed,
                "expected_baseline": BASELINE[dataset],
                "rejection_reasons": {
                    reason: count
                    for reason, count in counts.items()
                    if reason != "VALID"
                },
                "bytes_scanned": result["bytes_scanned"],
                "query_id": result["query_id"],
            }

            print(
                json.dumps(
                    results[dataset],
                    indent=4,
                )
            )

        except Exception as exc:
            logger.exception("Athena operation failed.")

            failures += 1

            results[dataset] = {
                "status": "FAILED",
                "error": str(exc),
            }

            print(f"FAILED: {exc}")

    summary = {
        "status": (
            "SUCCESS"
            if failures == 0
            else "FAILED"
        ),
        "airlabs_enabled": True,
        "baseline_verification": args.VERIFY_BASELINE,
        "datasets_tested": len(results),
        "datasets_passed": len(results) - failures,
        "datasets_failed": failures,
        "total_valid_records": total_valid,
        "total_rejected_records": total_rejected,
        "total_raw_records": total_valid + total_rejected,
        "total_bytes_scanned": total_bytes,
        "results": results,
    }

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output = OUTPUT_DIR / "athena_silver_sql_test.json"

    output.write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8",
    )

    print("\nFINAL TRANSFORMATION SUMMARY")
    print(json.dumps(summary, indent=4))

    print(
        f"\nReport saved: {output}"
    )

    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()