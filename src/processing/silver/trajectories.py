import json
import math

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from src.processing.common.schemas import TRAJECTORY_SCHEMA
from src.processing.common.transforms import (
    attach_lineage,
    clean_string,
    clean_upper,
    epoch_to_timestamp,
    ground_status,
    normalize_altitude,
    normalize_epoch,
    split_quality,
    valid_coordinates,
    valid_icao24,
)


def safe_number(value) -> float | None:
    if isinstance(value, bool):
        return None

    if not isinstance(value, (int, float)):
        return None

    if not math.isfinite(value):
        return None

    return float(value)


def safe_integer(value) -> int | None:
    if isinstance(value, bool):
        return None

    if isinstance(value, int):
        return value

    return None


def safe_string(value) -> str | None:
    if isinstance(value, str):
        return value

    return None


def get_value(point: list, index: int):
    if index < len(point):
        return point[index]

    return None


def parse_trace_file(
    source_file: str,
    content: str,
) -> list[dict]:

    payload = json.loads(content)

    if not isinstance(payload, dict):
        raise TypeError("Invalid trajectory payload")

    trace = payload.get("trace")

    if not isinstance(trace, list):
        raise TypeError("Invalid trajectory array")

    records = []

    for point in trace:
        if not isinstance(point, list):
            point = []

        altitude = get_value(point, 3)

        if isinstance(altitude, bool):
            altitude = None

        metadata = get_value(point, 8)

        records.append({
            "icao24": safe_string(payload.get("icao")),
            "registration": safe_string(payload.get("r")),
            "aircraft_type": safe_string(payload.get("t")),
            "aircraft_description": safe_string(
                payload.get("desc")
            ),
            "base_timestamp": safe_number(
                payload.get("timestamp")
            ),
            "offset_seconds": safe_number(
                get_value(point, 0)
            ),
            "latitude": safe_number(
                get_value(point, 1)
            ),
            "longitude": safe_number(
                get_value(point, 2)
            ),
            "altitude_raw": (
                str(altitude)
                if isinstance(altitude, (str, int, float))
                else None
            ),
            "ground_speed_knots": safe_number(
                get_value(point, 4)
            ),
            "track_degrees": safe_number(
                get_value(point, 5)
            ),
            "trace_flags": safe_integer(
                get_value(point, 6)
            ),
            "vertical_rate_fpm": safe_number(
                get_value(point, 7)
            ),
            "source_type": safe_string(
                get_value(point, 9)
            ),
            "geometric_altitude_ft": safe_number(
                get_value(point, 10)
            ),
            "geometric_vertical_rate_fpm": safe_number(
                get_value(point, 11)
            ),
            "indicated_airspeed_knots": safe_number(
                get_value(point, 12)
            ),
            "roll_degrees": safe_number(
                get_value(point, 13)
            ),
            "trace_metadata": (
                json.dumps(
                    metadata,
                    separators=(",", ":"),
                )
                if isinstance(metadata, dict)
                else None
            ),
            "source_file": source_file,
        })

    return records


def transform_trajectories(
    spark: SparkSession,
    paths: list[str],
    lineage: DataFrame,
) -> tuple[DataFrame, DataFrame]:

    if not paths:
        raise ValueError("No trajectory files supplied")

    files = spark.sparkContext.wholeTextFiles(
        ",".join(paths)
    )

    records = files.flatMap(
        lambda item: parse_trace_file(
            item[0],
            item[1],
        )
    )

    trajectories = spark.createDataFrame(
        records,
        schema=TRAJECTORY_SCHEMA,
    )

    trajectories = attach_lineage(
        trajectories,
        lineage,
    )

    trajectories = (
        trajectories
        .withColumn(
            "icao24",
            F.lower(clean_string(F.col("icao24"))),
        )
        .withColumn(
            "registration",
            clean_upper(F.col("registration")),
        )
        .withColumn(
            "aircraft_type",
            clean_upper(F.col("aircraft_type")),
        )
        .withColumn(
            "altitude_ft",
            normalize_altitude(F.col("altitude_raw")),
        )
        .withColumn(
            "on_ground",
            ground_status(F.col("altitude_raw")),
        )
        .withColumn(
            "base_epoch",
            normalize_epoch(F.col("base_timestamp")),
        )
        .withColumn(
            "observed_epoch",
            F.col("base_epoch")
            + F.col("offset_seconds"),
        )
        .withColumn(
            "observed_at",
            epoch_to_timestamp(F.col("observed_epoch")),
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
            ~valid_icao24(F.col("icao24")),
            "invalid_icao24",
        )
        .when(
            ~valid_coordinates(
                F.col("latitude"),
                F.col("longitude"),
            ),
            "invalid_coordinates",
        )
        .when(
            F.col("base_epoch").isNull(),
            "invalid_base_timestamp",
        )
        .when(
            F.col("offset_seconds").isNull()
            | F.isnan("offset_seconds")
            | ~F.col("offset_seconds").between(
                0.0,
                86400.0 * 7,
            ),
            "invalid_trace_offset",
        )
        .when(
            F.col("observed_at").isNull(),
            "invalid_observation_timestamp",
        )
        .when(
            F.col("observed_at")
            > F.col("ingested_at")
            + F.expr("INTERVAL 5 MINUTES"),
            "future_observation",
        )
    )

    valid, rejected = split_quality(
        trajectories,
        rejection_reason,
    )

    valid = valid.withColumn(
        "trajectory_point_id",
        F.sha2(
            F.concat_ws(
                "|",
                F.col("icao24"),
                F.unix_micros(
                    "observed_at"
                ).cast("string"),
                F.col("latitude").cast("string"),
                F.col("longitude").cast("string"),
            ),
            256,
        ),
    )

    deduplication_window = (
        Window
        .partitionBy("trajectory_point_id")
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
            "base_timestamp",
            "base_epoch",
            "observed_epoch",
            "altitude_raw",
        )
    )

    return valid, rejected