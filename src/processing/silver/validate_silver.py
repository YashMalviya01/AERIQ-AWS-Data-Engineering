import json
from pathlib import Path

from pyspark.sql import functions as F

from src.processing.common.bronze_inventory import (
    DATASET_PROVIDERS,
)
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
    "flight_routes": [
        "flight_observation_id",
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
        coordinate_flag_mismatches = 0
        invalid_timestamps = 0

        additional_checks = {}
        additional_metrics = {}

        # Coordinate quality validation
        if {
            "latitude",
            "longitude",
        }.issubset(dataframe.columns):

            coordinate_condition = (
                F.col("latitude").isNotNull()
                & F.col("longitude").isNotNull()
                & ~F.isnan("latitude")
                & ~F.isnan("longitude")
                & F.col("latitude").between(-90, 90)
                & F.col("longitude").between(-180, 180)
            )

            coordinate_condition = F.coalesce(
                coordinate_condition,
                F.lit(False),
            )

            invalid_coordinates = dataframe.filter(
                ~coordinate_condition
            ).count()

            if dataset == "flight_routes":

                coordinate_flag_mismatches = (
                    dataframe.filter(
                        ~F.col(
                            "has_valid_coordinates"
                        ).eqNullSafe(
                            coordinate_condition
                        )
                    ).count()
                )

        # Timestamp validation
        timestamp_column = None

        if "observed_at" in dataframe.columns:
            timestamp_column = "observed_at"

        elif "snapshot_at" in dataframe.columns:
            timestamp_column = "snapshot_at"

        if timestamp_column:

            invalid_timestamps = dataframe.filter(
                F.col(timestamp_column).isNull()
                | (
                    F.col(timestamp_column)
                    > F.col("ingested_at")
                    + F.expr("INTERVAL 5 MINUTES")
                )
            ).count()

        # AirLabs allows incomplete coordinates,
        # provided the quality flag is accurate.
        coordinates_passed = (
            coordinate_flag_mismatches == 0
            if dataset == "flight_routes"
            else invalid_coordinates == 0
        )

        checks = {
            "record_count_matches": (
                record_count == expected_count
            ),
            "non_empty": record_count > 0,
            "unique_primary_keys": duplicate_keys == 0,
            "non_null_primary_keys": null_keys == 0,
            "complete_lineage": missing_lineage == 0,
            "valid_source_paths": invalid_source_paths == 0,
            "valid_coordinates": coordinates_passed,
            "valid_timestamps": invalid_timestamps == 0,
        }

        # AirLabs-specific validation
        if dataset == "flight_routes":

            invalid_providers = dataframe.filter(
                F.col("provider").isNull()
                | (
                    F.col("provider")
                    != DATASET_PROVIDERS[dataset]
                )
            ).count()

            invalid_statuses = dataframe.filter(
                F.col("flight_status").isNull()
                | ~F.col("flight_status").isin(
                    "en-route",
                    "landed",
                    "scheduled",
                )
            ).count()

            invalid_identifiers = dataframe.filter(
                F.col("icao24").isNull()
                | ~F.col("icao24").rlike(
                    r"^[0-9a-f]{6}$"
                )
            ).count()

            expected_icao_route = (
                F.col("departure_icao").isNotNull()
                & F.col("arrival_icao").isNotNull()
            )

            expected_iata_route = (
                F.col("departure_iata").isNotNull()
                & F.col("arrival_iata").isNotNull()
            )

            expected_complete_route = (
                expected_icao_route
                | expected_iata_route
            )

            route_flag_mismatches = dataframe.filter(
                ~F.col("has_icao_route").eqNullSafe(
                    expected_icao_route
                )
                | ~F.col("has_iata_route").eqNullSafe(
                    expected_iata_route
                )
                | ~F.col("has_complete_route").eqNullSafe(
                    expected_complete_route
                )
            ).count()

            status_flag_mismatches = dataframe.filter(
                ~F.col("is_en_route").eqNullSafe(
                    F.col("flight_status") == "en-route"
                )
            ).count()

            complete_icao_routes = dataframe.filter(
                F.col("has_icao_route")
            ).count()

            complete_iata_routes = dataframe.filter(
                F.col("has_iata_route")
            ).count()

            complete_routes = dataframe.filter(
                F.col("has_complete_route")
            ).count()

            valid_coordinate_records = dataframe.filter(
                F.col("has_valid_coordinates")
            ).count()

            additional_checks = {
                "valid_provider": (
                    invalid_providers == 0
                ),
                "valid_flight_status": (
                    invalid_statuses == 0
                ),
                "valid_icao24_identifiers": (
                    invalid_identifiers == 0
                ),
                "consistent_route_flags": (
                    route_flag_mismatches == 0
                ),
                "consistent_status_flags": (
                    status_flag_mismatches == 0
                ),
            }

            additional_metrics = {
                "invalid_providers": invalid_providers,
                "invalid_statuses": invalid_statuses,
                "invalid_identifiers": invalid_identifiers,
                "coordinate_flag_mismatches": (
                    coordinate_flag_mismatches
                ),
                "route_flag_mismatches": (
                    route_flag_mismatches
                ),
                "status_flag_mismatches": (
                    status_flag_mismatches
                ),
                "complete_icao_routes": (
                    complete_icao_routes
                ),
                "complete_iata_routes": (
                    complete_iata_routes
                ),
                "complete_routes": complete_routes,
                "incomplete_routes": (
                    record_count - complete_routes
                ),
                "valid_coordinate_records": (
                    valid_coordinate_records
                ),
                "route_completeness_pct": round(
                    complete_routes
                    / max(record_count, 1)
                    * 100,
                    2,
                ),
                "coordinate_completeness_pct": round(
                    valid_coordinate_records
                    / max(record_count, 1)
                    * 100,
                    2,
                ),
            }

            checks.update(additional_checks)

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

        if dataset == "flight_routes":

            print("\nFLIGHT STATUS DISTRIBUTION")
            print("=" * 60)

            dataframe.groupBy(
                "flight_status"
            ).count().orderBy(
                F.desc("count")
            ).show()

            print("\nAIRLABS QUALITY METRICS")
            print("=" * 60)

            print(
                json.dumps(
                    additional_metrics,
                    indent=2,
                )
            )

        return {
            "dataset": dataset,
            "records": record_count,
            "duplicate_keys": duplicate_keys,
            "null_keys": null_keys,
            "missing_lineage": missing_lineage,
            "invalid_source_paths": invalid_source_paths,
            "invalid_coordinates": invalid_coordinates,
            "invalid_timestamps": invalid_timestamps,
            **additional_metrics,
            "checks": checks,
            "status": (
                "PASS"
                if all(checks.values())
                else "FAIL"
            ),
        }

    finally:
        dataframe.unpersist()


def validate_quarantine(
    spark,
    dataset,
    expected_count,
):
    path = (
        ROOT
        / "quarantine"
        / "silver"
        / dataset
    )

    if not path.exists():
        return {
            "dataset": dataset,
            "expected_records": expected_count,
            "actual_records": 0,
            "count_matches": False,
        }

    parquet_files = list(
        path.rglob("*.parquet")
    )

    # Spark can produce an empty partitioned output
    # without readable Parquet data files.
    if not parquet_files:

        actual_count = 0

    else:

        rejected = spark.read.parquet(str(path))

        actual_count = rejected.count()

        if actual_count > 0:

            print(f"\nQUARANTINE: {dataset}")
            print("=" * 60)

            rejected.groupBy(
                "rejection_reason"
            ).count().show(truncate=False)

            if dataset == "aircraft_positions":

                rejected.select(
                    "icao24",
                    "source_type",
                    "aircraft_type",
                    "rejection_reason",
                ).show(30, truncate=False)

    return {
        "dataset": dataset,
        "expected_records": expected_count,
        "actual_records": actual_count,
        "count_matches": (
            actual_count == expected_count
        ),
    }


def main():

    metrics = json.loads(
        (ROOT / "silver_metrics.json").read_text(
            encoding="utf-8"
        )
    )

    if metrics.get("status") != "SUCCESS":
        raise RuntimeError(
            "Cannot validate an unsuccessful ETL run"
        )

    dataset_metrics = metrics["datasets"]

    if not dataset_metrics:
        raise RuntimeError(
            "No datasets found in ETL metrics"
        )

    dataset_names = [
        item["dataset"]
        for item in dataset_metrics
    ]

    if len(dataset_names) != len(set(dataset_names)):
        raise RuntimeError(
            "Duplicate datasets in ETL metrics"
        )

    unknown_datasets = (
        set(dataset_names) - set(DATASETS)
    )

    if unknown_datasets:
        raise ValueError(
            f"Unknown datasets: {unknown_datasets}"
        )

    spark = create_spark(local=True)

    results = []
    quarantine_results = []

    try:

        # Validate only datasets processed by
        # the latest successful ETL execution.
        for item in dataset_metrics:

            dataset = item["dataset"]

            results.append(
                validate_dataset(
                    spark,
                    dataset,
                    DATASETS[dataset],
                    item["valid_records"],
                )
            )

            quarantine_results.append(
                validate_quarantine(
                    spark,
                    dataset,
                    item["rejected_records"],
                )
            )

        total_records = sum(
            result["records"]
            for result in results
        )

        rejected_count = sum(
            result["actual_records"]
            for result in quarantine_results
        )

        quarantine_check = (
            all(
                result["count_matches"]
                for result in quarantine_results
            )
            and rejected_count
            == metrics["total_rejected_records"]
        )

        airlabs_processed = (
            "flight_routes" in dataset_names
        )

        global_checks = {
            "total_record_count_matches": (
                total_records
                == metrics["total_valid_records"]
            ),
            "quarantine_count_matches": (
                quarantine_check
            ),
            "dataset_count_matches": (
                len(results)
                == metrics["datasets_processed"]
            ),
            "airlabs_processing_status_matches": (
                airlabs_processed
                == metrics.get(
                    "airlabs_processed",
                    False,
                )
            ),
        }

        print("\nGLOBAL VALIDATION CHECKS")
        print("=" * 60)

        for name, passed in global_checks.items():

            status = "PASS" if passed else "FAIL"

            print(f"[{status}] {name}")

        passed = (
            sum(
                sum(result["checks"].values())
                for result in results
            )
            + sum(global_checks.values())
        )

        total = (
            sum(
                len(result["checks"])
                for result in results
            )
            + len(global_checks)
        )

        summary = {
            "status": (
                "PASS"
                if passed == total
                else "FAIL"
            ),
            "airlabs_enabled": metrics.get(
                "airlabs_enabled",
                False,
            ),
            "airlabs_validated": airlabs_processed,
            "datasets_validated": len(results),
            "total_records": total_records,
            "quarantined_records": rejected_count,
            "quarantine_count_matches": quarantine_check,
            "checks_passed": passed,
            "checks_failed": total - passed,
            "total_checks": total,
            "global_checks": global_checks,
            "quarantine": quarantine_results,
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