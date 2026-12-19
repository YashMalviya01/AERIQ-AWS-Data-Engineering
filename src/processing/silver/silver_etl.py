import argparse
import json
import logging
import re
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import boto3
from pyspark import StorageLevel
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from src.processing.common.bronze_inventory import (
    discover_bronze,
)
from src.processing.common.schemas import LINEAGE_SCHEMA
from src.processing.silver.airports import transform_airports
from src.processing.silver.flight_routes import transform_flight_routes
from src.processing.silver.network import transform_network
from src.processing.silver.positions import transform_positions
from src.processing.silver.trajectories import (
    transform_trajectories,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger("aeriq.silver")

TRANSFORMATIONS = {
    "aircraft_positions": transform_positions,
    "aircraft_trajectories": transform_trajectories,
    "airports": transform_airports,
    "network_statistics": transform_network,
    "flight_routes": transform_flight_routes,
}


def parse_arguments():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--DATA_BUCKET",
        required=True,
    )

    parser.add_argument(
        "--ENVIRONMENT",
        default="dev",
    )

    parser.add_argument(
        "--PROFILE",
        default=None,
    )

    parser.add_argument(
        "--REGION",
        default="ap-southeast-2",
    )

    parser.add_argument(
        "--LOCAL",
        action="store_true",
    )

    parser.add_argument(
        "--LOCAL_DIR",
        default="data/processing",
    )

    parser.add_argument(
        "--DATASET",
        choices=list(TRANSFORMATIONS),
        default=None,
    )

    parser.add_argument(
        "--INCLUDE_AIRLABS",
        action="store_true",
        default=False,
        help="Include AirLabs only after data-use authorization",
    )

    parser.add_argument("--JOB_NAME", default=None)

    args, _ = parser.parse_known_args()
    if not args.LOCAL and not args.JOB_NAME:
        parser.error("Cloud execution requires --JOB_NAME")
    if not args.LOCAL and args.PROFILE:
        parser.error("Cloud execution uses the Glue IAM role, not a CLI profile")
    args.execution_id = str(uuid4())

    if args.DATASET == "flight_routes" and not args.INCLUDE_AIRLABS:
        parser.error(
            "flight_routes requires --INCLUDE_AIRLABS and data-use authorization"
        )

    return args


def create_spark(local: bool) -> SparkSession:
    builder = (
        SparkSession.builder
        .appName("AERIQ-Silver-ETL")
        .config(
            "spark.sql.session.timeZone",
            "UTC",
        )
        .config(
            "spark.sql.ansi.enabled",
            "false",
        )
        .config(
            "spark.sql.parquet.compression.codec",
            "snappy",
        )
        .config(
            "spark.sql.adaptive.enabled",
            "true",
        )
        .config(
            "spark.sql.shuffle.partitions",
            "8",
        )
    )

    if local:
        builder = (
            builder
            .master("local[2]")
            .config("spark.ui.enabled", "false")
            .config(
                "spark.driver.bindAddress",
                "127.0.0.1",
            )
            .config(
                "spark.driver.host",
                "127.0.0.1",
            )
        )

    spark = builder.getOrCreate()

    spark.sparkContext.setLogLevel("WARN")

    return spark


def local_file_uri(path: Path) -> str:
    """
    Generate a local file URI without percent-encoding
    Hive-style partition directory names.
    """
    return f"file://{path.resolve().as_posix()}"


def prepare_local_inventory(
    inventory: list[dict],
    s3_client,
    local_dir: str,
) -> list[dict]:

    prepared = []

    for item in inventory:
        local_path = (
            Path(local_dir)
            / item["key"]
        ).resolve()

        local_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        s3_client.download_file(
            item["bucket"],
            item["key"],
            str(local_path),
        )

        record = dict(item)

        record["source_file"] = local_file_uri(
            local_path
        )

        prepared.append(record)

    return prepared


def create_lineage(
    spark: SparkSession,
    inventory: list[dict],
):
    fields = LINEAGE_SCHEMA.fieldNames()

    records = [
        {
            field: item.get(field)
            for field in fields
        }
        for item in inventory
    ]

    return spark.createDataFrame(
        records,
        schema=LINEAGE_SCHEMA,
    )


def output_paths(args, dataset: str):
    if args.LOCAL:
        root = Path(args.LOCAL_DIR).resolve()

        return (
            str(root / "silver" / dataset),
            str(root / "quarantine" / "silver" / dataset),
        )

    root = f"s3://{args.DATA_BUCKET}"

    return (
        f"{root}/silver/runs/{args.execution_id}/{dataset}/",
        f"{root}/quarantine/silver/runs/{args.execution_id}/{dataset}/",
    )


def process_dataset(
    spark,
    dataset,
    inventory,
    args,
):
    started = perf_counter()

    selected = [
        item
        for item in inventory
        if item["dataset"] == dataset
    ]

    if not selected:
        raise ValueError(
            f"No Bronze files found for {dataset}"
        )

    paths = [
        item["source_file"]
        for item in selected
    ]

    lineage = create_lineage(
        spark,
        selected,
    )

    transform = TRANSFORMATIONS[dataset]

    logger.info(
        "Processing %s from %s objects",
        dataset,
        len(paths),
    )

    valid, rejected = transform(
        spark,
        paths,
        lineage,
    )

    valid = valid.persist(
        StorageLevel.MEMORY_AND_DISK
    )

    rejected = rejected.persist(
        StorageLevel.MEMORY_AND_DISK
    )

    try:
        valid_count = valid.count()
        rejected_count = rejected.count()

        rejection_breakdown = {
            row["rejection_reason"]: row["count"]
            for row in (
                rejected
                .groupBy("rejection_reason")
                .count()
                .collect()
            )
        }

        if rejection_breakdown.get(
            "missing_lineage",
            0,
        ):
            raise RuntimeError(
                f"Lineage validation failed for {dataset}"
            )

        if valid_count == 0:
            raise RuntimeError(
                f"No valid records for {dataset}"
            )

        silver_path, quarantine_path = (
            output_paths(args, dataset)
        )

        valid_output = valid
        rejected_output = rejected

        if args.LOCAL:
            local_prefix = (
                local_file_uri(Path(args.LOCAL_DIR))
                + "/"
            )

            source_pattern = (
                "^" + re.escape(local_prefix)
            )

            s3_prefix = (
                f"s3://{args.DATA_BUCKET}/"
            )

            valid_output = valid.withColumn(
                "source_file",
                F.regexp_replace(
                    F.col("source_file"),
                    source_pattern,
                    s3_prefix,
                ),
            )

            rejected_output = rejected.withColumn(
                "source_file",
                F.regexp_replace(
                    F.col("source_file"),
                    source_pattern,
                    s3_prefix,
                ),
            )

        mode = "overwrite" if args.LOCAL else "errorifexists"

        (
            valid_output
            .coalesce(2)
            .write
            .mode(mode)
            .partitionBy("ingestion_date")
            .parquet(silver_path)
        )

        (
            rejected_output
            .coalesce(1)
            .write
            .mode(mode)
            .partitionBy("ingestion_date")
            .parquet(quarantine_path)
        )

        metrics = {
            "dataset": dataset,
            "source_objects": len(paths),
            "valid_records": valid_count,
            "rejected_records": rejected_count,
            "rejection_breakdown": rejection_breakdown,
            "silver_path": silver_path,
            "quarantine_path": quarantine_path,
            "duration_seconds": round(
                perf_counter() - started,
                2,
            ),
        }

        logger.info(
            "DATASET_METRICS %s",
            json.dumps(metrics),
        )

        return metrics

    finally:
        valid.unpersist()
        rejected.unpersist()


def main():
    args = parse_arguments()

    started = perf_counter()

    session = boto3.Session(
        profile_name=args.PROFILE,
        region_name=args.REGION,
    )

    s3_client = session.client("s3")

    inventory = discover_bronze(
        args.DATA_BUCKET,
        s3_client=s3_client,
        include_airlabs=args.INCLUDE_AIRLABS,
    )

    if args.DATASET:
        inventory = [
            item
            for item in inventory
            if item["dataset"] == args.DATASET
        ]

    available_datasets = {item["dataset"] for item in inventory}

    if args.DATASET and args.DATASET not in available_datasets:
        raise ValueError(f"No Bronze files found for {args.DATASET}")

    if args.LOCAL:
        inventory = prepare_local_inventory(
            inventory, s3_client, args.LOCAL_DIR
        )
        spark = create_spark(True)
        job = None
    else:
        from awsglue.context import GlueContext
        from awsglue.job import Job
        from pyspark import SparkContext

        context = GlueContext(SparkContext.getOrCreate())
        spark = context.spark_session
        for key, value in {
            "spark.sql.session.timeZone": "UTC",
            "spark.sql.ansi.enabled": "false",
            "spark.sql.parquet.compression.codec": "snappy",
            "spark.sql.adaptive.enabled": "true",
            "spark.sql.shuffle.partitions": "8",
        }.items():
            spark.conf.set(key, value)
        job = Job(context)
        job.init(args.JOB_NAME, {"JOB_NAME": args.JOB_NAME})

    results = []

    try:
        for dataset in TRANSFORMATIONS:
            if dataset == "flight_routes" and not args.INCLUDE_AIRLABS:
                continue

            if args.DATASET and dataset != args.DATASET:
                continue

            if dataset == "flight_routes" and dataset not in available_datasets:
                raise ValueError("AirLabs enabled but no Bronze objects found")

            metrics = process_dataset(
                spark,
                dataset,
                inventory,
                args,
            )

            results.append(metrics)

        summary = {
            "status": "SUCCESS",
            "environment": args.ENVIRONMENT,
            "execution_mode": "local" if args.LOCAL else "glue",
            "execution_id": args.execution_id,
            "airlabs_enabled": args.INCLUDE_AIRLABS,
            "airlabs_processed": any(
                item["dataset"] == "flight_routes" for item in results
            ),
            "source_objects": len(inventory),
            "datasets_processed": len(results),
            "total_valid_records": sum(
                item["valid_records"]
                for item in results
            ),
            "total_rejected_records": sum(
                item["rejected_records"]
                for item in results
            ),
            "duration_seconds": round(
                perf_counter() - started,
                2,
            ),
            "datasets": results,
        }

        print("\nSILVER ETL SUMMARY")
        print("=" * 60)
        print(json.dumps(summary, indent=2))

        if args.LOCAL:
            metrics_path = Path(args.LOCAL_DIR) / "silver_metrics.json"
            metrics_path.write_text(
                json.dumps(summary, indent=2), encoding="utf-8"
            )
        else:
            job.commit()
            s3_client.put_object(
                Bucket=args.DATA_BUCKET,
                Key=f"silver/runs/{args.execution_id}/metrics.json",
                Body=json.dumps(summary, indent=2).encode("utf-8"),
                ContentType="application/json",
            )

    finally:
        spark.stop()


if __name__ == "__main__":
    main()