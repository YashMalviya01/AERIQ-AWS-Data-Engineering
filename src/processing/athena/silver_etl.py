import argparse
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from src.processing.athena.query_executor import (
    AthenaQueryExecutor,
)

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[3]

SQL_DIR = ROOT / "sql" / "athena" / "silver"
OUTPUT_DIR = ROOT / "data" / "processing"

DATASETS = {
    "aircraft_positions": {
        "keys": "observation_id, region_id",
        "order": "ingested_at DESC, snapshot_at DESC, source_file",
    },
    "aircraft_trajectories": {
        "keys": "trajectory_point_id",
        "order": "ingested_at DESC, source_file",
    },
    "airports": {
        "keys": "airport_id, ingestion_date",
        "order": "ingested_at DESC, source_file",
    },
    "flight_routes": {
        "keys": "flight_observation_id",
        "order": "ingested_at DESC, source_file",
    },
    "network_statistics": {
        "keys": "snapshot_id",
        "order": "source_file",
    },
}


def verify_previous_validation():

    path = OUTPUT_DIR / "athena_silver_sql_test.json"

    if not path.exists():
        raise RuntimeError(
            "Silver SQL validation report not found."
        )

    report = json.loads(path.read_text())

    if (
        report["status"] != "SUCCESS"
        or report["datasets_passed"] != 5
        or report["datasets_failed"] != 0
        or not report.get("baseline_verification")
    ):
        raise RuntimeError(
            "Silver SQL validation must pass before CTAS."
        )

    logger.info("Silver SQL validation gate passed.")

    return report


def load_transformation(dataset, bronze):

    path = SQL_DIR / f"{dataset}.sql"

    sql = path.read_text().strip().rstrip(";")

    if not sql:
        raise RuntimeError(f"Empty SQL file: {path}")

    return sql.replace("{bronze}", bronze)


def create_parquet_table(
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

    return int(result["rows"][0]["records"])


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--DATA_BUCKET",
        default="aeriq-data-lake-562732751818",
    )

    parser.add_argument(
        "--PROFILE",
        default="aeriq",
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

    baseline = verify_previous_validation()

    bronze = f"aeriq_{args.ENVIRONMENT}_bronze"
    silver = f"aeriq_{args.ENVIRONMENT}_silver"

    run_id = uuid4().hex

    started_at = datetime.now(UTC)

    executor = AthenaQueryExecutor(
        bucket=args.DATA_BUCKET,
        profile=args.PROFILE,
        region=args.REGION,
        environment=args.ENVIRONMENT,
    )

    transformations = {
        dataset: load_transformation(dataset, bronze)
        for dataset in DATASETS
    }

    summary = {
        "status": "RUNNING",
        "processing_run_id": run_id,
        "started_at": started_at.isoformat(),
        "airlabs_enabled": True,
        "datasets": {},
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output = OUTPUT_DIR / "athena_silver_metrics.json"

    total_valid = 0
    total_rejected = 0
    total_duplicates = 0

    try:

        for dataset, config in DATASETS.items():

            logger.info("Processing: %s", dataset)

            transformation = transformations[dataset]

            table = f"{dataset}_{run_id}"

            location = (
                f"s3://{args.DATA_BUCKET}/silver/"
                f"{dataset}/processing_run_id={run_id}/"
            )

            valid_sql = f"""
                WITH transformed AS (
                    {transformation}
                ),
                ranked AS (
                    SELECT *,
                        ROW_NUMBER() OVER (
                            PARTITION BY {config["keys"]}
                            ORDER BY {config["order"]}
                        ) AS dedup_rank
                    FROM transformed
                    WHERE rejection_reason IS NULL
                )
                SELECT *
                FROM ranked
                WHERE dedup_rank = 1
            """

            result = create_parquet_table(
                executor,
                silver,
                table,
                location,
                valid_sql,
            )

            valid_count = count_records(
                executor,
                silver,
                table,
            )

            expected = baseline["results"][dataset]

            expected_valid = expected["valid_records"]
            expected_rejected = expected["rejected_records"]

            quarantine_table = None
            quarantine_location = None
            rejected_count = 0

            if expected_rejected > 0:

                quarantine_table = (
                    f"quarantine_{dataset}_{run_id}"
                )

                quarantine_location = (
                    f"s3://{args.DATA_BUCKET}/quarantine/"
                    f"silver/{dataset}/"
                    f"processing_run_id={run_id}/"
                )

                quarantine_sql = f"""
                    SELECT *
                    FROM (
                        {transformation}
                    ) AS transformed
                    WHERE rejection_reason IS NOT NULL
                """

                create_parquet_table(
                    executor,
                    silver,
                    quarantine_table,
                    quarantine_location,
                    quarantine_sql,
                )

                rejected_count = count_records(
                    executor,
                    silver,
                    quarantine_table,
                )

            duplicates = expected_valid - valid_count

            summary["datasets"][dataset] = {
                "table": f"{silver}.{table}",
                "location": location,
                "valid_records": valid_count,
                "rejected_records": rejected_count,
                "duplicates_removed": duplicates,
                "quarantine_table": (
                    f"{silver}.{quarantine_table}"
                    if quarantine_table
                    else None
                ),
                "quarantine_location": quarantine_location,
                "query_id": result["query_id"],
                "bytes_scanned": result["bytes_scanned"],
            }

            if duplicates < 0:
                raise RuntimeError(
                    f"{dataset}: unexpected record count."
                )

            if rejected_count != expected_rejected:
                raise RuntimeError(
                    f"{dataset}: quarantine count mismatch."
                )

            total_valid += valid_count
            total_rejected += rejected_count
            total_duplicates += duplicates

            logger.info(
                "%s: valid=%s rejected=%s duplicates=%s",
                dataset,
                valid_count,
                rejected_count,
                duplicates,
            )

            output.write_text(
                json.dumps(summary, indent=4)
            )

        total_raw = (
            total_valid
            + total_rejected
            + total_duplicates
        )

        if total_raw != baseline["total_raw_records"]:
            raise RuntimeError(
                "Global record reconciliation failed."
            )

        summary.update({
            "status": "SUCCESS",
            "datasets_processed": len(DATASETS),
            "total_valid_records": total_valid,
            "total_rejected_records": total_rejected,
            "total_duplicates_removed": total_duplicates,
            "total_raw_records": total_raw,
        })

    except Exception as exc:

        summary["status"] = "FAILED"
        summary["error"] = str(exc)

        logger.exception("Silver ETL failed.")

    finally:

        finished_at = datetime.now(UTC)

        summary["finished_at"] = finished_at.isoformat()

        summary["duration_seconds"] = round(
            (finished_at - started_at).total_seconds(),
            2,
        )

        output.write_text(
            json.dumps(summary, indent=4)
        )

        print(json.dumps(summary, indent=4))

    if summary["status"] != "SUCCESS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()