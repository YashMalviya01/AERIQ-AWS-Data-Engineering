from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from src.processing.common.schemas import (
    FLIGHT_ROUTES_SCHEMA,
)
from src.processing.common.transforms import (
    attach_lineage,
    clean_string,
    clean_upper,
    epoch_to_timestamp,
    normalize_epoch,
    split_quality,
    valid_coordinates,
    valid_icao24,
)


def transform_flight_routes(
    spark: SparkSession,
    paths: list[str],
    lineage: DataFrame,
) -> tuple[DataFrame, DataFrame]:

    raw = (
        spark.read
        .schema(FLIGHT_ROUTES_SCHEMA)
        .option("multiLine", "true")
        .option("mode", "FAILFAST")
        .json(paths)
        .withColumn(
            "source_file",
            F.input_file_name(),
        )
    )

    flights = raw.select(
        "source_file",
        F.explode("response").alias("flight"),
    )

    dataframe = flights.select(
        "source_file",

        F.lower(
            clean_string(F.col("flight.hex"))
        ).alias("icao24"),

        clean_upper(
            F.col("flight.reg_number")
        ).alias("registration"),

        clean_upper(
            F.col("flight.flight_icao")
        ).alias("flight_icao"),

        clean_upper(
            F.col("flight.flight_iata")
        ).alias("flight_iata"),

        clean_upper(
            F.col("flight.dep_icao")
        ).alias("departure_icao"),

        clean_upper(
            F.col("flight.dep_iata")
        ).alias("departure_iata"),

        clean_upper(
            F.col("flight.arr_icao")
        ).alias("arrival_icao"),

        clean_upper(
            F.col("flight.arr_iata")
        ).alias("arrival_iata"),

        clean_upper(
            F.col("flight.airline_icao")
        ).alias("airline_icao"),

        clean_upper(
            F.col("flight.aircraft_icao")
        ).alias("aircraft_type"),

        F.col("flight.lat").alias("latitude"),

        F.col("flight.lng").alias("longitude"),

        F.col("flight.updated").alias(
            "updated_raw"
        ),

        F.lower(
            clean_string(F.col("flight.status"))
        ).alias("flight_status"),
    )

    dataframe = attach_lineage(
        dataframe,
        lineage,
    )

    dataframe = (
        dataframe
        .withColumn(
            "updated_epoch",
            normalize_epoch(F.col("updated_raw")),
        )
        .withColumn(
            "observed_at",
            epoch_to_timestamp(
                F.col("updated_epoch")
            ),
        )
        .withColumn(
            "has_valid_coordinates",
            valid_coordinates(
                F.col("latitude"),
                F.col("longitude"),
            ),
        )
        .withColumn(
            "has_icao_route",
            F.col("departure_icao").isNotNull()
            & F.col("arrival_icao").isNotNull(),
        )
        .withColumn(
            "has_iata_route",
            F.col("departure_iata").isNotNull()
            & F.col("arrival_iata").isNotNull(),
        )
        .withColumn(
            "has_complete_route",
            F.col("has_icao_route")
            | F.col("has_iata_route"),
        )
        .withColumn(
            "is_en_route",
            F.col("flight_status") == "en-route",
        )
    )

    rejection_reason = (
        F.when(
            F.col("run_id").isNull()
            | F.col("ingested_at").isNull()
            | F.col("ingestion_date").isNull(),
            F.lit("missing_lineage"),
        )
        .when(
            ~valid_icao24(F.col("icao24")),
            F.lit("invalid_icao24"),
        )
        .when(
            F.col("observed_at").isNull(),
            F.lit("invalid_timestamp"),
        )
        .when(
            F.col("observed_at")
            > F.col("ingested_at")
            + F.expr("INTERVAL 5 MINUTES"),
            F.lit("future_timestamp"),
        )
        .when(
            F.col("flight_status").isNull(),
            F.lit("missing_flight_status"),
        )
        .when(
            ~F.col("flight_status").isin(
                "en-route",
                "landed",
                "scheduled",
            ),
            F.lit("unknown_flight_status"),
        )
    )

    valid, rejected = split_quality(
        dataframe,
        rejection_reason,
    )

    valid = valid.withColumn(
        "flight_observation_id",
        F.sha2(
            F.concat_ws(
                "|",
                F.col("icao24"),
                F.unix_micros(
                    F.col("observed_at")
                ).cast("string"),
                F.coalesce(
                    F.col("flight_icao"),
                    F.col("flight_iata"),
                    F.lit("UNKNOWN"),
                ),
            ),
            256,
        ),
    )

    deduplication_window = (
        Window.partitionBy(
            "flight_observation_id"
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
        .drop(
            "_row_number",
            "updated_raw",
            "updated_epoch",
        )
    )

    return valid, rejected