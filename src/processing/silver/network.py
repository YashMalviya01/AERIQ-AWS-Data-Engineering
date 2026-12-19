from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from src.processing.common.schemas import NETWORK_SCHEMA
from src.processing.common.transforms import (
    attach_lineage,
    split_quality,
)


def transform_network(
    spark: SparkSession,
    paths: list[str],
    lineage: DataFrame,
) -> tuple[DataFrame, DataFrame]:

    if not paths:
        raise ValueError("No network statistics files supplied")

    raw = (
        spark.read
        .schema(NETWORK_SCHEMA)
        .option("multiLine", "true")
        .option("mode", "FAILFAST")
        .json(paths)
        .withColumn(
            "source_file",
            F.input_file_name(),
        )
    )

    network = raw.select(
        "source_file",

        F.col("global.aircraft").alias(
            "aircraft_count"
        ),

        F.col("global.beast").alias(
            "beast_count"
        ),

        F.col("global.mlat").alias(
            "mlat_count"
        ),
    )

    network = attach_lineage(
        network,
        lineage,
    )

    rejection_reason = (
        F.when(
            F.col("run_id").isNull()
            | F.col("ingested_at").isNull()
            | F.col("ingestion_date").isNull(),
            "missing_lineage",
        )
        .when(
            F.col("aircraft_count").isNull()
            | (F.col("aircraft_count") < 0),
            "invalid_aircraft_count",
        )
        .when(
            F.col("beast_count").isNull()
            | (F.col("beast_count") < 0),
            "invalid_beast_count",
        )
        .when(
            F.col("mlat_count").isNull()
            | (F.col("mlat_count") < 0),
            "invalid_mlat_count",
        )
    )

    valid, rejected = split_quality(
        network,
        rejection_reason,
    )

    valid = (
        valid
        .withColumn(
            "snapshot_id",
            F.sha2(
                F.concat_ws(
                    "|",
                    F.col("provider"),
                    F.col("run_id"),
                    F.unix_micros(
                        "ingested_at"
                    ).cast("string"),
                ),
                256,
            ),
        )
        .withColumn(
            "snapshot_at",
            F.col("ingested_at"),
        )
        .withColumn(
            "timestamp_source",
            F.lit("ingestion_metadata"),
        )
    )

    deduplication_window = (
        Window
        .partitionBy("snapshot_id")
        .orderBy(
            F.col("source_file").asc(),
        )
    )

    valid = (
        valid
        .withColumn(
            "_row_number",
            F.row_number().over(
                deduplication_window
            ),
        )
        .filter(F.col("_row_number") == 1)
        .drop("_row_number")
    )

    return valid, rejected