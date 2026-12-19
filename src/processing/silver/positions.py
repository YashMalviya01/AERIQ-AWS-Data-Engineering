from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from src.processing.common.schemas import POSITIONS_SCHEMA
from src.processing.common.transforms import (
    attach_lineage,
    classify_entity,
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


def transform_positions(
    spark: SparkSession,
    paths: list[str],
    lineage: DataFrame,
) -> tuple[DataFrame, DataFrame]:

    if not paths:
        raise ValueError("No aircraft position files supplied")

    raw = (
        spark.read
        .schema(POSITIONS_SCHEMA)
        .option("multiLine", "true")
        .option("mode", "FAILFAST")
        .json(paths)
        .withColumn("source_file", F.input_file_name())
    )

    flattened = raw.select(
        "source_file",
        F.col("now").alias("snapshot_raw"),
        F.explode("ac").alias("aircraft"),
    )

    positions = flattened.select(
        "source_file",
        "snapshot_raw",

        F.lower(
            clean_string(F.col("aircraft.hex"))
        ).alias("icao24"),

        clean_upper(
            F.col("aircraft.flight")
        ).alias("callsign"),

        clean_upper(
            F.col("aircraft.r")
        ).alias("registration"),

        clean_upper(
            F.col("aircraft.t")
        ).alias("aircraft_type"),

        clean_string(
            F.col("aircraft.type")
        ).alias("source_type"),

        F.col("aircraft.lat").alias("latitude"),
        F.col("aircraft.lon").alias("longitude"),

        normalize_altitude(
            F.col("aircraft.alt_baro")
        ).alias("altitude_ft"),

        F.col("aircraft.alt_geom").alias(
            "geometric_altitude_ft"
        ),

        ground_status(
            F.col("aircraft.alt_baro")
        ).alias("on_ground"),

        F.col("aircraft.gs").alias(
            "ground_speed_knots"
        ),

        F.col("aircraft.ias").alias(
            "indicated_airspeed_knots"
        ),

        F.col("aircraft.tas").alias(
            "true_airspeed_knots"
        ),

        F.col("aircraft.mach").alias("mach"),

        F.col("aircraft.track").alias(
            "track_degrees"
        ),

        F.col("aircraft.baro_rate").alias(
            "vertical_rate_fpm"
        ),

        F.col("aircraft.geom_rate").alias(
            "geometric_vertical_rate_fpm"
        ),

        F.col("aircraft.wd").alias(
            "wind_direction"
        ),

        F.col("aircraft.ws").alias(
            "wind_speed_knots"
        ),

        F.col("aircraft.oat").alias(
            "outside_air_temperature"
        ),

        F.col("aircraft.tat").alias(
            "total_air_temperature"
        ),

        clean_string(
            F.col("aircraft.squawk")
        ).alias("squawk"),

        clean_string(
            F.col("aircraft.emergency")
        ).alias("emergency"),

        clean_upper(
            F.col("aircraft.category")
        ).alias("emitter_category"),

        F.col("aircraft.seen").alias(
            "message_age_seconds"
        ),

        F.col("aircraft.seen_pos").alias(
            "position_age_seconds"
        ),

        F.col("aircraft.messages").alias(
            "message_count"
        ),

        F.col("aircraft.rssi").alias("rssi"),
        F.col("aircraft.nic").alias("nic"),
        F.col("aircraft.nac_p").alias("nac_p"),
        F.col("aircraft.nac_v").alias("nac_v"),

        F.col("aircraft.dst").alias(
            "distance_from_region_nm"
        ),

        F.col("aircraft.dir").alias(
            "bearing_from_region"
        ),
    )

    positions = attach_lineage(positions, lineage)

    positions = (
        positions
        .withColumn(
            "snapshot_epoch",
            normalize_epoch(F.col("snapshot_raw")),
        )
        .withColumn(
            "observed_epoch",
            F.col("snapshot_epoch")
            - F.col("position_age_seconds"),
        )
        .withColumn(
            "snapshot_at",
            epoch_to_timestamp(
                F.col("snapshot_epoch")
            ),
        )
        .withColumn(
            "observed_at",
            epoch_to_timestamp(
                F.col("observed_epoch")
            ),
        )
        .withColumn(
            "entity_type",
            classify_entity(
                F.col("aircraft_type"),
                F.col("emitter_category"),
            ),
        )
    )

    rejection_reason = (
        F.when(
            F.col("run_id").isNull()
            | F.col("ingested_at").isNull()
            | F.col("ingestion_date").isNull()
            | F.col("region_id").isNull(),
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
            F.col("snapshot_epoch").isNull(),
            "invalid_snapshot_timestamp",
        )
        .when(
            F.col("position_age_seconds").isNull()
            | F.isnan("position_age_seconds")
            | ~F.col("position_age_seconds").between(
                0.0,
                86400.0,
            ),
            "invalid_position_age",
        )
        .when(
            F.col("observed_at").isNull(),
            "invalid_observation_timestamp",
        )
    )

    valid, rejected = split_quality(
        positions,
        rejection_reason,
    )

    valid = valid.withColumn(
        "observation_id",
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
        .partitionBy(
            "observation_id",
            "region_id",
        )
        .orderBy(
            F.col("ingested_at").desc(),
            F.col("snapshot_at").desc(),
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
            "snapshot_raw",
            "snapshot_epoch",
            "observed_epoch",
        )
    )

    return valid, rejected