import pytest
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from src.processing.common.transforms import (
    classify_entity,
    clean_string,
    epoch_to_timestamp,
    ground_status,
    normalize_altitude,
    normalize_epoch,
    valid_coordinates,
    valid_icao24,
)


@pytest.fixture(scope="module")
def spark():
    session = (
        SparkSession.builder
        .appName("AERIQ-Processing-Tests")
        .master("local[2]")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.driver.host", "127.0.0.1")
        .getOrCreate()
    )

    yield session

    session.stop()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (1797672961501.0, 1797672961.501),
        (1797572201.068, 1797572201.068),
        (0.0, None),
        (-100.0, None),
        (None, None),
    ],
)
def test_normalize_epoch(spark, raw, expected):
    result = (
        spark.range(1)
        .select(
            normalize_epoch(
                F.lit(raw)
            ).alias("value")
        )
        .first()["value"]
    )

    if expected is None:
        assert result is None
    else:
        assert result == pytest.approx(
            expected,
            rel=0,
            abs=1e-6,
        )


@pytest.mark.parametrize(
    ("raw", "altitude", "on_ground"),
    [
        ("32000", 32000.0, False),
        ("ground", None, True),
        ("GROUND", None, True),
        ("-100", -100.0, False),
        ("invalid", None, None),
        (None, None, None),
    ],
)
def test_altitude(spark, raw, altitude, on_ground):
    result = (
        spark.range(1)
        .select(
            normalize_altitude(
                F.lit(raw)
            ).alias("altitude"),
            ground_status(
                F.lit(raw)
            ).alias("on_ground"),
        )
        .first()
    )

    assert result["altitude"] == altitude
    assert result["on_ground"] == on_ground


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("KLM195  ", "KLM195"),
        ("  B738 ", "B738"),
        ("", None),
        ("   ", None),
        (None, None),
    ],
)
def test_clean_string(spark, raw, expected):
    result = (
        spark.range(1)
        .select(
            clean_string(
                F.lit(raw)
            ).alias("value")
        )
        .first()["value"]
    )

    assert result == expected


@pytest.mark.parametrize(
    ("latitude", "longitude", "expected"),
    [
        (51.47, -0.45, True),
        (-90.0, 180.0, True),
        (91.0, 0.0, False),
        (0.0, 181.0, False),
        (None, 0.0, False),
        (float("nan"), 0.0, False),
    ],
)
def test_coordinates(
    spark,
    latitude,
    longitude,
    expected,
):
    result = (
        spark.range(1)
        .select(
            valid_coordinates(
                F.lit(latitude).cast("double"),
                F.lit(longitude).cast("double"),
            ).alias("valid")
        )
        .first()["valid"]
    )

    assert result == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("484561", True),
        ("abcdef", True),
        ("12345", False),
        ("xyz123", False),
        ("~abcde", False),
        (None, False),
    ],
)
def test_icao24(spark, raw, expected):
    result = (
        spark.range(1)
        .select(
            valid_icao24(
                F.lit(raw)
            ).alias("valid")
        )
        .first()["valid"]
    )

    assert result == expected


@pytest.mark.parametrize(
    ("aircraft_type", "category", "expected"),
    [
        ("B738", "A3", "aircraft"),
        ("B77W", "A5", "aircraft"),
        ("GND", None, "ground_vehicle"),
        ("EMER", "C1", "ground_vehicle"),
        (None, "C2", "ground_vehicle"),
        (None, "C3", "ground_obstacle"),
        (None, None, "unknown"),
    ],
)
def test_entity_classification(
    spark,
    aircraft_type,
    category,
    expected,
):
    result = (
        spark.range(1)
        .select(
            classify_entity(
                F.lit(aircraft_type),
                F.lit(category),
            ).alias("entity_type")
        )
        .first()["entity_type"]
    )

    assert result == expected


def test_timestamp_precision(spark):
    result = (
        spark.range(1)
        .select(
            F.unix_micros(
                epoch_to_timestamp(
                    F.lit(1797672961.501)
                )
            ).alias("value")
        )
        .first()["value"]
    )

    assert result == 1797672961501000