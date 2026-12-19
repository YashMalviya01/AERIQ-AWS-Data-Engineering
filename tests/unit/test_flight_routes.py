import json

import pytest
from pyspark.sql import SparkSession

from src.processing.common.schemas import LINEAGE_SCHEMA
from src.processing.silver.flight_routes import (
    transform_flight_routes,
)


@pytest.fixture(scope="module")
def spark():
    session = (
        SparkSession.builder
        .master("local[2]")
        .appName("AERIQ-AirLabs-Tests")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.ui.enabled", "false")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .getOrCreate()
    )

    session.sparkContext.setLogLevel("ERROR")

    yield session

    session.stop()


def make_flight(**overrides):
    flight = {
        "hex": "abcdef",
        "reg_number": "TEST123",
        "flight_icao": "TST101",
        "flight_iata": "TS101",
        "dep_icao": "EGLL",
        "dep_iata": "LHR",
        "arr_icao": "KJFK",
        "arr_iata": "JFK",
        "airline_icao": "TST",
        "aircraft_icao": "B789",
        "lat": 51.47,
        "lng": -0.45,
        "updated": 1797613200,
        "status": "en-route",
    }

    flight.update(overrides)

    return flight


def run_transform(spark, tmp_path, records):
    path = tmp_path / "flights.json"

    path.write_text(
        json.dumps({"response": records}),
        encoding="utf-8",
    )

    source_file = path.as_uri()

    metadata = {
        "dataset": "flight_routes",
        "source_file": source_file,
        "ingestion_date": "2026-12-18",
        "run_id": "synthetic-test-run",
        "event_id": None,
        "parent_run_id": None,
        "provider": "airlabs",
        "region_id": None,
        "ingested_at": "2026-12-18T17:01:04+00:00",
        "size_bytes": path.stat().st_size,
        "sha256": None,
    }

    lineage = spark.createDataFrame(
        [
            tuple(
                metadata.get(field)
                for field in LINEAGE_SCHEMA.fieldNames()
            )
        ],
        schema=LINEAGE_SCHEMA,
    )

    return transform_flight_routes(
        spark,
        [source_file],
        lineage,
    )


def test_valid_flight(spark, tmp_path):
    valid, rejected = run_transform(
        spark,
        tmp_path,
        [make_flight()],
    )

    rows = valid.collect()

    assert len(rows) == 1
    assert rejected.count() == 0
    assert rows[0].icao24 == "abcdef"
    assert rows[0].departure_icao == "EGLL"
    assert rows[0].arrival_icao == "KJFK"
    assert rows[0].has_complete_route is True
    assert rows[0].has_valid_coordinates is True
    assert rows[0].is_en_route is True
    assert len(rows[0].flight_observation_id) == 64


def test_identifier_normalization(spark, tmp_path):
    valid, _ = run_transform(
        spark,
        tmp_path,
        [
            make_flight(
                hex=" ABCDEF ",
                dep_icao=" egll ",
                arr_icao=" kjfk ",
                status=" EN-ROUTE ",
            )
        ],
    )

    row = valid.first()

    assert row.icao24 == "abcdef"
    assert row.departure_icao == "EGLL"
    assert row.arrival_icao == "KJFK"
    assert row.flight_status == "en-route"


@pytest.mark.parametrize(
    "identifier",
    ["~abcdef", "invalid", "", None],
)
def test_invalid_identifier(
    spark,
    tmp_path,
    identifier,
):
    valid, rejected = run_transform(
        spark,
        tmp_path,
        [make_flight(hex=identifier)],
    )

    assert valid.count() == 0
    assert rejected.first().rejection_reason == (
        "invalid_icao24"
    )


def test_missing_coordinates(spark, tmp_path):
    valid, rejected = run_transform(
        spark,
        tmp_path,
        [make_flight(lat=None, lng=None)],
    )

    assert rejected.count() == 0
    assert valid.first().has_valid_coordinates is False


def test_invalid_coordinates(spark, tmp_path):
    valid, rejected = run_transform(
        spark,
        tmp_path,
        [make_flight(lat=100.0, lng=200.0)],
    )

    assert rejected.count() == 0
    assert valid.first().has_valid_coordinates is False


def test_incomplete_route(spark, tmp_path):
    valid, rejected = run_transform(
        spark,
        tmp_path,
        [
            make_flight(
                arr_icao=None,
                arr_iata=None,
            )
        ],
    )

    assert rejected.count() == 0
    assert valid.first().has_complete_route is False


def test_iata_route_fallback(spark, tmp_path):
    valid, _ = run_transform(
        spark,
        tmp_path,
        [
            make_flight(
                dep_icao=None,
                arr_icao=None,
            )
        ],
    )

    row = valid.first()

    assert row.has_icao_route is False
    assert row.has_iata_route is True
    assert row.has_complete_route is True


@pytest.mark.parametrize(
    "status",
    ["en-route", "landed", "scheduled"],
)
def test_supported_status(
    spark,
    tmp_path,
    status,
):
    valid, rejected = run_transform(
        spark,
        tmp_path,
        [make_flight(status=status)],
    )

    assert rejected.count() == 0
    assert valid.first().flight_status == status


def test_unknown_status(spark, tmp_path):
    valid, rejected = run_transform(
        spark,
        tmp_path,
        [make_flight(status="unknown")],
    )

    assert valid.count() == 0
    assert rejected.first().rejection_reason == (
        "unknown_flight_status"
    )


def test_missing_status(spark, tmp_path):
    valid, rejected = run_transform(
        spark,
        tmp_path,
        [make_flight(status=None)],
    )

    assert valid.count() == 0
    assert rejected.first().rejection_reason == (
        "missing_flight_status"
    )


def test_invalid_timestamp(spark, tmp_path):
    valid, rejected = run_transform(
        spark,
        tmp_path,
        [make_flight(updated=None)],
    )

    assert valid.count() == 0
    assert rejected.first().rejection_reason == (
        "invalid_timestamp"
    )


def test_future_timestamp(spark, tmp_path):
    valid, rejected = run_transform(
        spark,
        tmp_path,
        [make_flight(updated=1797616800)],
    )

    assert valid.count() == 0
    assert rejected.first().rejection_reason == (
        "future_timestamp"
    )


def test_millisecond_timestamp(spark, tmp_path):
    valid, rejected = run_transform(
        spark,
        tmp_path,
        [make_flight(updated=1797613200000)],
    )

    assert valid.count() == 1
    assert rejected.count() == 0


def test_duplicate_observations(spark, tmp_path):
    flight = make_flight()

    valid, rejected = run_transform(
        spark,
        tmp_path,
        [flight, flight],
    )

    assert valid.count() == 1
    assert rejected.count() == 0


def test_multiple_observations(spark, tmp_path):
    valid, rejected = run_transform(
        spark,
        tmp_path,
        [
            make_flight(updated=1797613100),
            make_flight(updated=1797613200),
        ],
    )

    assert valid.count() == 2
    assert rejected.count() == 0


def test_lineage_preservation(spark, tmp_path):
    valid, _ = run_transform(
        spark,
        tmp_path,
        [make_flight()],
    )

    row = valid.first()

    assert row.provider == "airlabs"
    assert row.dataset == "flight_routes"
    assert row.run_id == "synthetic-test-run"
    assert row.source_file.endswith("flights.json")
    assert row.ingested_at is not None
    assert row.ingestion_date is not None