import json
from pathlib import Path

from pyspark.sql import functions as F

from src.processing.silver.silver_etl import create_spark

ROOT = Path("data/processing")

DATASETS = {
    "aircraft_positions": [
        "observation_id",
        "region_id",
    ],
    "aircraft_trajectories": [
        "trajectory_point_id",
    ],
    "airports": [
        "airport_id",
        "ingestion_date",
    ],
    "network_statistics": [
        "snapshot_id",
    ],
}


def validate_dataset(
    spark,
    dataset,
    primary_keys,
    expected_count,
):
    path = ROOT / "silver" / dataset

    dataframe = spark.read.parquet(str(path))
    dataframe = dataframe.cache()

    try:
        record_count = dataframe.count()

        duplicate_keys = (
            dataframe.groupBy(*primary_keys)
            .count()
            .filter(F.col("count") > 1)
            .count()
        )

        null_condition = F.lit(False)

        for key in primary_keys:
            null_condition = (
                null_condition | F.col(key).isNull()
            )

        null_keys = dataframe.filter(
            null_condition
        ).count()

        missing_lineage = dataframe.filter(
            F.col("run_id").isNull()
            | F.col("ingested_at").isNull()
            | F.col("ingestion_date").isNull()
        ).count()

        invalid_source_paths = dataframe.filter(
            F.col("source_file").isNull()
            | ~F.col("source_file").startswith(
                "s3://"
            )
        ).count()

        invalid_coordinates = 0

        if {
            "latitude",
            "longitude",
        }.issubset(dataframe.columns):

            invalid_coordinates = dataframe.filter(
                F.col("latitude").isNull()
                | F.col("longitude").isNull()
                | F.isnan("latitude")
                | F.isnan("longitude")
                | ~F.col("latitude").between(-90, 90)
                | ~F.col("longitude").between(-180, 180)
            ).count()

        invalid_timestamps = 0

        if "observed_at" in dataframe.columns:
            invalid_timestamps = dataframe.filter(
                F.col("observed_at").isNull()
                | (
                    F.col("observed_at")
                    > F.col("ingested_at")
                    + F.expr("INTERVAL 5 MINUTES")
                )
            ).count()

        checks = {
            "record_count_matches": (
                record_count == expected_count
            ),
            "non_empty": record_count > 0,
            "unique_primary_keys": duplicate_keys == 0,
            "non_null_primary_keys": null_keys == 0,
            "complete_lineage": missing_lineage == 0,
            "valid_source_paths": invalid_source_paths == 0,
            "valid_coordinates": invalid_coordinates == 0,
            "valid_timestamps": invalid_timestamps == 0,
        }

        print(f"\nDATASET: {dataset}")
        print("=" * 60)

        dataframe.groupBy(
            "ingestion_date"
        ).count().orderBy(
            "ingestion_date"
        ).show()

        for name, passed in checks.items():
            status = "PASS" if passed else "FAIL"
            print(f"[{status}] {name}")

        return {
            "dataset": dataset,
            "records": record_count,
            "duplicate_keys": duplicate_keys,
            "null_keys": null_keys,
            "missing_lineage": missing_lineage,
            "invalid_source_paths": invalid_source_paths,
            "invalid_coordinates": invalid_coordinates,
            "invalid_timestamps": invalid_timestamps,
            "checks": checks,
            "status": (
                "PASS"
                if all(checks.values())
                else "FAIL"
            ),
        }

    finally:
        dataframe.unpersist()


def main():
    metrics = json.loads(
        (ROOT / "silver_metrics.json").read_text(
            encoding="utf-8"
        )
    )

    expected_counts = {
        item["dataset"]: item["valid_records"]
        for item in metrics["datasets"]
    }

    spark = create_spark(local=True)

    results = []

    try:
        for dataset, primary_keys in DATASETS.items():
            results.append(
                validate_dataset(
                    spark,
                    dataset,
                    primary_keys,
                    expected_counts[dataset],
                )
            )

        rejected = spark.read.parquet(
            str(
                ROOT
                / "quarantine"
                / "silver"
                / "aircraft_positions"
            )
        )

        print("\nQUARANTINED AIRCRAFT IDENTIFIERS")
        print("=" * 60)

        rejected.select(
            "icao24",
            "source_type",
            "aircraft_type",
            "rejection_reason",
        ).show(30, truncate=False)

        rejected_count = rejected.count()

        quarantine_check = (
            rejected_count
            == metrics["total_rejected_records"]
        )

        passed = sum(
            sum(result["checks"].values())
            for result in results
        ) + int(quarantine_check)

        total = sum(
            len(result["checks"])
            for result in results
        ) + 1

        summary = {
            "status": (
                "PASS" if passed == total else "FAIL"
            ),
            "datasets_validated": len(results),
            "total_records": sum(
                result["records"]
                for result in results
            ),
            "quarantined_records": rejected_count,
            "quarantine_count_matches": quarantine_check,
            "checks_passed": passed,
            "checks_failed": total - passed,
            "total_checks": total,
            "datasets": results,
        }

        print("\nSILVER VALIDATION SUMMARY")
        print("=" * 60)
        print(json.dumps(summary, indent=2))

        (ROOT / "silver_validation.json").write_text(
            json.dumps(summary, indent=2),
            encoding="utf-8",
        )

        if passed != total:
            raise SystemExit(1)

    finally:
        spark.stop()


if __name__ == "__main__":
    main()