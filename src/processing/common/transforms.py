from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F


def clean_string(column: Column) -> Column:
    value = F.trim(column.cast("string"))

    return F.when(
        F.length(value) > 0,
        value,
    ).otherwise(F.lit(None).cast("string"))


def clean_upper(column: Column) -> Column:
    return F.upper(clean_string(column))


def normalize_epoch(column: Column) -> Column:
    value = column.cast("double")

    normalized = (
        F.when(value >= 1e12, value / 1000.0)
        .otherwise(value)
    )

    return F.when(
        normalized.between(946684800, 4102444800),
        normalized,
    ).otherwise(F.lit(None).cast("double"))


def epoch_to_timestamp(column: Column) -> Column:
    return F.timestamp_micros(
        F.round(column * 1_000_000).cast("long")
    )


def valid_coordinates(
    latitude: Column,
    longitude: Column,
) -> Column:
    return (
        latitude.isNotNull()
        & longitude.isNotNull()
        & ~F.isnan(latitude)
        & ~F.isnan(longitude)
        & latitude.between(-90.0, 90.0)
        & longitude.between(-180.0, 180.0)
    )


def valid_icao24(column: Column) -> Column:
    return F.coalesce(
        column.rlike("^[0-9a-f]{6}$"),
        F.lit(False),
    )


def normalize_altitude(column: Column) -> Column:
    value = F.lower(F.trim(column.cast("string")))

    return F.when(
        value.rlike(r"^-?\d+(\.\d+)?$"),
        value.cast("double"),
    ).otherwise(F.lit(None).cast("double"))


def ground_status(column: Column) -> Column:
    value = F.lower(F.trim(column.cast("string")))

    return (
        F.when(value == "ground", F.lit(True))
        .when(
            value.rlike(r"^-?\d+(\.\d+)?$"),
            F.lit(False),
        )
        .otherwise(F.lit(None).cast("boolean"))
    )


def classify_entity(
    aircraft_type: Column,
    emitter_category: Column,
) -> Column:
    aircraft_type = clean_upper(aircraft_type)
    emitter_category = clean_upper(emitter_category)

    return (
        F.when(
            aircraft_type.isin("GND", "EMER")
            | emitter_category.isin("C1", "C2"),
            F.lit("ground_vehicle"),
        )
        .when(
            emitter_category.isin("C3", "C4", "C5"),
            F.lit("ground_obstacle"),
        )
        .when(
            emitter_category.isin(
                "A1", "A2", "A3", "A4",
                "A5", "A6", "A7",
                "B1", "B2", "B4", "B6",
            ),
            F.lit("aircraft"),
        )
        .when(
            aircraft_type.isNotNull()
            & ~aircraft_type.isin("UNKN", "ZZZZ"),
            F.lit("aircraft"),
        )
        .otherwise(F.lit("unknown"))
    )


def normalize_source_path(column: Column) -> Column:
    return F.regexp_replace(
        F.regexp_replace(
            column,
            r"^s3[an]://",
            "s3://",
        ),
        r"^file:/+",
        "file:///",
    )


def attach_lineage(
    dataframe: DataFrame,
    lineage: DataFrame,
) -> DataFrame:

    dataframe = dataframe.withColumn(
        "source_file",
        normalize_source_path(F.col("source_file")),
    )

    lineage = lineage.withColumn(
        "source_file",
        normalize_source_path(F.col("source_file")),
    )

    return (
        dataframe.join(
            F.broadcast(lineage),
            on="source_file",
            how="left",
        )
        .withColumn(
            "ingested_at",
            F.to_timestamp("ingested_at"),
        )
        .withColumn(
            "ingestion_date",
            F.to_date("ingestion_date"),
        )
    )


def split_quality(
    dataframe: DataFrame,
    rejection_reason: Column,
) -> tuple[DataFrame, DataFrame]:
    evaluated = dataframe.withColumn(
        "rejection_reason",
        rejection_reason,
    )

    valid = (
        evaluated
        .filter(F.col("rejection_reason").isNull())
        .drop("rejection_reason")
    )

    rejected = evaluated.filter(
        F.col("rejection_reason").isNotNull()
    )

    return valid, rejected