from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from src.processing.common.schemas import AIRPORTS_SCHEMA
from src.processing.common.transforms import (
    attach_lineage,
    clean_string,
    clean_upper,
    split_quality,
    valid_coordinates,
)


def transform_airports(
    spark: SparkSession,
    paths: list[str],
    lineage: DataFrame,
) -> tuple[DataFrame, DataFrame]:

    if not paths:
        raise ValueError("No airport files supplied")

    raw = (
        spark.read
        .schema(AIRPORTS_SCHEMA)
        .option("header", "true")
        .option("multiLine", "true")
        .option("quote", '"')
        .option("escape", '"')
        .option("enforceSchema", "false")
        .option("mode", "FAILFAST")
        .csv(paths)
        .withColumn(
            "source_file",
            F.input_file_name(),
        )
    )

    airports = raw.select(
        "source_file",

        F.expr(
            "try_cast(id as bigint)"
        ).alias("airport_id"),

        clean_upper(
            F.col("ident")
        ).alias("ident"),

        clean_string(
            F.col("type")
        ).alias("airport_type"),

        clean_string(
            F.col("name")
        ).alias("airport_name"),

        F.expr(
            "try_cast(latitude_deg as double)"
        ).alias("latitude"),

        F.expr(
            "try_cast(longitude_deg as double)"
        ).alias("longitude"),

        F.expr(
            "try_cast(elevation_ft as double)"
        ).alias("elevation_ft"),

        clean_upper(
            F.col("continent")
        ).alias("continent"),

        clean_upper(
            F.col("iso_country")
        ).alias("country_code"),

        clean_upper(
            F.col("iso_region")
        ).alias("region_code"),

        clean_string(
            F.col("municipality")
        ).alias("municipality"),

        (
            F.when(
                F.lower(F.trim("scheduled_service")) == "yes",
                F.lit(True),
            )
            .when(
                F.lower(F.trim("scheduled_service")) == "no",
                F.lit(False),
            )
            .otherwise(F.lit(None).cast("boolean"))
        ).alias("scheduled_service"),

        clean_upper(
            F.col("icao_code")
        ).alias("icao_code"),

        clean_upper(
            F.col("iata_code")
        ).alias("iata_code"),

        clean_upper(
            F.col("gps_code")
        ).alias("gps_code"),

        clean_upper(
            F.col("local_code")
        ).alias("local_code"),

        clean_string(
            F.col("home_link")
        ).alias("home_link"),

        clean_string(
            F.col("wikipedia_link")
        ).alias("wikipedia_link"),

        clean_string(
            F.col("keywords")
        ).alias("keywords"),
    )

    airports = attach_lineage(
        airports,
        lineage,
    )

    airports = (
        airports
        .withColumn(
            "is_major_airport",
            F.col("airport_type").isin(
                "large_airport",
                "medium_airport",
            ),
        )
        .withColumn(
            "is_closed",
            F.col("airport_type") == "closed",
        )
    )

    rejection_reason = (
        F.when(
            F.col("run_id").isNull()
            | F.col("ingested_at").isNull()
            | F.col("ingestion_date").isNull(),
            "missing_lineage",
        )
        .when(
            F.col("airport_id").isNull()
            | (F.col("airport_id") <= 0),
            "invalid_airport_id",
        )
        .when(
            F.col("ident").isNull(),
            "missing_airport_identifier",
        )
        .when(
            F.col("airport_name").isNull(),
            "missing_airport_name",
        )
        .when(
            ~valid_coordinates(
                F.col("latitude"),
                F.col("longitude"),
            ),
            "invalid_coordinates",
        )
        .when(
            F.col("airport_type").isNull()
            | ~F.col("airport_type").isin(
                "large_airport",
                "medium_airport",
                "small_airport",
                "heliport",
                "seaplane_base",
                "balloonport",
                "closed",
            ),
            "invalid_airport_type",
        )
    )

    valid, rejected = split_quality(
        airports,
        rejection_reason,
    )

    deduplication_window = (
        Window
        .partitionBy(
            "airport_id",
            "ingestion_date",
        )
        .orderBy(
            F.col("ingested_at").desc(),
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