import argparse
import json
import logging
import re
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from src.processing.athena.query_executor import (
    AthenaQueryExecutor,
)
from src.processing.runtime.config import DEFAULT_AWS_PROFILE, OUTPUT_DIR, SQL_ROOT

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[3]

SQL_DIR = SQL_ROOT / "gold"



DIMENSIONS = (
    "dim_aircraft",
    "dim_aircraft_type",
    "dim_airports",
    "dim_routes",
    "dim_regions",
    "dim_date",
    "dim_time",
)

FACTS = (
    "fact_aircraft_positions",
    "fact_aircraft_trajectories",
    "fact_regional_traffic",
    "fact_altitude_distribution",
    "fact_speed_distribution",
    "fact_network_statistics",
    "fact_atmospheric_conditions",
    "fact_daily_traffic",
)


def verify_silver():

    path = OUTPUT_DIR / "athena_silver_validation.json"

    if not path.exists():
        raise RuntimeError(
            "Silver validation report not found."
        )

    report = json.loads(path.read_text())

    if (
        report["status"] != "SUCCESS"
        or report["checks_failed"] != 0
        or report["publication_status"] != "SUCCESS"
        or len(report["published_views"]) != 5
    ):
        raise RuntimeError(
            "Silver validation or publication failed."
        )

    run_id = report["processing_run_id"]

    if not re.fullmatch(r"[0-9a-f]{32}", run_id):
        raise RuntimeError(
            "Invalid Silver processing run ID."
        )

    logger.info(
        "Silver validation gate passed: %s checks",
        report["checks_passed"],
    )

    return report


def load_transformations(silver, silver_run_id):

    transformations = {}

    source_datasets = (
        "aircraft_positions",
        "aircraft_trajectories",
        "airports",
        "flight_routes",
        "network_statistics",
    )

    for category, tables in (
        ("dimensions", DIMENSIONS),
        ("facts", FACTS),
    ):

        for table in tables:

            path = SQL_DIR / category / f"{table}.sql"

            if not path.exists():
                raise RuntimeError(
                    f"Missing SQL file: {path}"
                )

            sql = path.read_text().strip().rstrip(";")

            if not sql:
                raise RuntimeError(
                    f"Empty SQL file: {path}"
                )

            # Pin every query to the validated Silver run.
            # Do not read potentially changing views.

            for dataset in source_datasets:

                placeholder = (
                    "{silver}." + dataset
                )

                physical_table = (
                    f"{silver}.{dataset}_{silver_run_id}"
                )

                sql = sql.replace(
                    placeholder,
                    physical_table,
                )

            if "{silver}" in sql:
                raise RuntimeError(
                    f"Unresolved placeholder: {table}"
                )

            transformations[table] = {
                "category": category,
                "sql": sql,
            }

    if len(transformations) != 15:
        raise RuntimeError(
            "Expected exactly 15 Gold transformations."
        )

    return transformations


def create_table(
    executor,
    database,
    table,
    location,
    transformation,
):

    sql = f"""
        CREATE TABLE {database}.{table}
        WITH (
            format = 'PARQUET',
            write_compression = 'SNAPPY',
            external_location = '{location}'
        )
        AS
        {transformation}
    """

    return executor.execute(
        sql,
        database=database,
    )


def count_records(executor, database, table):

    result = executor.query(
        f"""
        SELECT COUNT(*) AS records
        FROM {database}.{table}
        """,
        database=database,
    )

    return (
        int(result["rows"][0]["records"]),
        result["bytes_scanned"],
    )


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

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    silver_report = verify_silver()

    silver = f"aeriq_{args.ENVIRONMENT}_silver"
    gold = f"aeriq_{args.ENVIRONMENT}_gold"

    silver_run_id = silver_report["processing_run_id"]

    transformations = load_transformations(
        silver,
        silver_run_id,
    )

    executor = AthenaQueryExecutor(
        bucket=args.DATA_BUCKET,
        profile=args.PROFILE,
        region=args.REGION,
        environment=args.ENVIRONMENT,
    )

    run_id = uuid4().hex

    started_at = datetime.now(UTC)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output = OUTPUT_DIR / "athena_gold_metrics.json"

    summary = {
        "status": "RUNNING",
        "processing_run_id": run_id,
        "silver_processing_run_id": silver_run_id,
        "started_at": started_at.isoformat(),
        "airlabs_enabled": True,
        "dimensions_created": 0,
        "facts_created": 0,
        "tables_created": 0,
        "total_records": 0,
        "total_bytes_scanned": 0,
        "publication_status": "NOT_PUBLISHED",
        "tables": {},
    }

    expected_counts = {
        "dim_regions": 20,
        "dim_time": 1440,
    }

    silver_metrics = json.loads(
        (
            OUTPUT_DIR / "athena_silver_metrics.json"
        ).read_text()
    )

    if (
        silver_metrics["status"] != "SUCCESS"
        or silver_metrics["processing_run_id"]
        != silver_run_id
    ):
        raise RuntimeError(
            "Silver metrics and validation run mismatch."
        )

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

        expected_counts[fact] = (
            silver_metrics["datasets"][source][
                "valid_records"
            ]
        )

    output.write_text(
        json.dumps(summary, indent=4)
    )

    current_table = None

    try:

        for name, config in transformations.items():

            current_table = name

            category = config["category"]

            physical_table = f"{name}_{run_id}"

            location = (
                f"s3://{args.DATA_BUCKET}/gold/"
                f"{category}/{name}/"
                f"processing_run_id={run_id}/"
            )

            logger.info(
                "Creating %s: %s",
                category,
                name,
            )

            result = create_table(
                executor,
                gold,
                physical_table,
                location,
                config["sql"],
            )

            summary["tables"][name] = {
                "status": "CREATED",
                "category": category,
                "table": f"{gold}.{physical_table}",
                "location": location,
                "query_id": result["query_id"],
                "bytes_scanned": result["bytes_scanned"],
            }

            summary["total_bytes_scanned"] += (
                result["bytes_scanned"]
            )

            output.write_text(
                json.dumps(summary, indent=4)
            )

            records, count_bytes = count_records(
                executor,
                gold,
                physical_table,
            )

            summary["total_bytes_scanned"] += count_bytes

            expected = expected_counts.get(name)

            if expected is not None and records != expected:
                raise RuntimeError(
                    f"{name}: expected {expected}, "
                    f"received {records}"
                )

            if (
                records == 0
                and name != "fact_atmospheric_conditions"
            ):
                raise RuntimeError(
                    f"Unexpected empty table: {name}"
                )

            summary["tables"][name].update({
                "status": "SUCCESS",
                "records": records,
                "expected_records": expected,
                "count_query_bytes": count_bytes,
            })

            summary["tables_created"] += 1
            summary["total_records"] += records

            if category == "dimensions":
                summary["dimensions_created"] += 1
            else:
                summary["facts_created"] += 1

            logger.info(
                "SUCCESS: %s | records=%s | scanned=%.2f MiB",
                name,
                records,
                (
                    result["bytes_scanned"] + count_bytes
                ) / 1024**2,
            )

            output.write_text(
                json.dumps(summary, indent=4)
            )

        if summary["tables_created"] != 15:
            raise RuntimeError(
                "Gold table creation incomplete."
            )

        summary["status"] = "SUCCESS"

    except Exception as exc:

        summary["status"] = "FAILED"
        summary["failed_table"] = current_table
        summary["error"] = str(exc)

        logger.exception("Gold ETL failed.")

    finally:

        finished_at = datetime.now(UTC)

        summary["finished_at"] = finished_at.isoformat()

        summary["duration_seconds"] = round(
            (finished_at - started_at).total_seconds(),
            2,
        )

        summary["total_mib_scanned"] = round(
            summary["total_bytes_scanned"] / 1024**2,
            4,
        )

        output.write_text(
            json.dumps(summary, indent=4)
        )

        print("\nFINAL GOLD ETL SUMMARY")

        print(json.dumps({
            key: value
            for key, value in summary.items()
            if key != "tables"
        }, indent=4))

        print("\nGOLD TABLE RECORD COUNTS")

        for name, details in summary["tables"].items():

            print(
                f"{name}: "
                f"{details.get('records', 'UNVERIFIED')}"
            )

        print(f"\nReport: {output}")

    if summary["status"] != "SUCCESS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()