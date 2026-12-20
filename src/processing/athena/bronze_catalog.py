import argparse
import json
import logging
from datetime import UTC, datetime

import boto3

from src.processing.athena.query_executor import (
    AthenaQueryExecutor,
)
from src.processing.common.bronze_inventory import (
    discover_bronze,
)
from src.processing.runtime.config import SQL_ROOT

logger = logging.getLogger(__name__)

SQL_DIR = SQL_ROOT / "bronze"

DATASETS = (
    "aircraft_positions",
    "aircraft_trajectories",
    "airports",
    "network_statistics",
    "flight_routes",
)


def publish_inventory(s3, bucket, inventory):

    generated_at = datetime.now(UTC).isoformat()

    records = [
        {
            **item,
            "inventory_generated_at": generated_at,
        }
        for item in inventory
    ]

    body = "\n".join(
        json.dumps(record) for record in records
    ) + "\n"

    key = "reference/athena/source_inventory/inventory.jsonl"

    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=body.encode("utf-8"),
        ContentType="application/x-ndjson",
        ServerSideEncryption="AES256",
    )

    logger.info(
        "Published inventory: %s records to s3://%s/%s",
        len(records),
        bucket,
        key,
    )

    return key


def register_tables(executor, bucket, environment):

    database = f"aeriq_{environment}_bronze"

    results = []

    for table in (*DATASETS, "source_inventory"):

        path = SQL_DIR / f"{table}.sql"

        sql = path.read_text().format(
            bucket=bucket,
            database=database,
        )

        result = executor.execute(
            sql,
            database=database,
        )

        results.append({
            "table": table,
            **result,
        })

        logger.info("Registered table: %s", table)

    return results


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--DATA_BUCKET", required=True)
    parser.add_argument("--PROFILE", default=None)
    parser.add_argument("--REGION", default="ap-southeast-2")
    parser.add_argument("--ENVIRONMENT", default="dev")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    session = boto3.Session(
        profile_name=args.PROFILE,
        region_name=args.REGION,
    )

    s3 = session.client("s3")

    inventory = discover_bronze(
        args.DATA_BUCKET,
        s3_client=s3,
        include_airlabs=True,
    )

    if not inventory:
        raise RuntimeError("Bronze inventory is empty")

    inventory_key = publish_inventory(
        s3,
        args.DATA_BUCKET,
        inventory,
    )

    executor = AthenaQueryExecutor(
        bucket=args.DATA_BUCKET,
        profile=args.PROFILE,
        region=args.REGION,
        environment=args.ENVIRONMENT,
    )

    results = register_tables(
        executor,
        args.DATA_BUCKET,
        args.ENVIRONMENT,
    )

    print(json.dumps({
        "status": "SUCCESS",
        "source_objects": len(inventory),
        "inventory_key": inventory_key,
        "tables_registered": len(results),
        "airlabs_enabled": True,
        "tables": results,
    }, indent=4))


if __name__ == "__main__":
    main()