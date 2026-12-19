"""Unit tests for the S3 claim check event publisher."""

import hashlib
import json
from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from src.ingestion.producer.event_publisher import EventPublisher
from src.ingestion.producer.settings import Settings


@pytest.fixture
def settings():
    return Settings(
        environment="dev",
        region="ap-southeast-2",
        data_bucket="aeriq-test-data-lake",
        stream_name="aeriq-test-stream",
        quota_table="aeriq-test-quotas",
        pipeline_table="aeriq-test-runs",
        adsb_daily_limit=500,
        airlabs_monthly_limit=1000,
        max_regional_requests=20,
        max_trace_requests=10,
        request_interval_seconds=5,
        airlabs_storage_allowed=False,
    )


@pytest.fixture
def s3():
    return MagicMock()


@pytest.fixture
def kinesis():
    client = MagicMock()

    client.put_record.return_value = {
        "ShardId": "shardId-000000000000",
        "SequenceNumber": "123456789",
    }

    return client


@pytest.fixture
def publisher(settings, s3, kinesis):
    return EventPublisher(
        settings=settings,
        s3_client=s3,
        kinesis_client=kinesis,
    )


@pytest.fixture
def sample_event():
    return {
        "run_id": str(uuid4()),
        "dataset": "aircraft_positions",
        "source_id": "LHR",
        "provider": "adsb",
        "payload": {
            "ac": [
                {
                    "hex": "407131",
                    "lat": 51.78,
                    "lon": -6.56,
                },
            ],
        },
        "record_count": 1,
        "ingested_at": datetime(2026, 12, 19, tzinfo=UTC),
    }


def test_json_serialization(publisher):
    payload = {"ac": [{"hex": "407131"}]}

    body, content_type, extension = publisher.serialize_payload(payload)

    assert json.loads(body) == payload
    assert content_type == "application/json"
    assert extension == "json"


def test_csv_serialization(publisher):
    payload = "ident,name\nEGLL,Heathrow"

    body, content_type, extension = publisher.serialize_payload(payload)

    assert body.decode("utf-8") == payload
    assert content_type == "text/csv"
    assert extension == "csv"


def test_invalid_payload_type(publisher):
    with pytest.raises(TypeError):
        publisher.serialize_payload(123)


def test_deterministic_event_id(publisher):
    run_id = str(uuid4())

    first = publisher.generate_event_id(run_id, "aircraft_positions", "LHR")

    second = publisher.generate_event_id(run_id, "aircraft_positions", "LHR")

    assert first == second


def test_distinct_source_event_ids(publisher):
    run_id = str(uuid4())

    first = publisher.generate_event_id(run_id, "aircraft_positions", "LHR")

    second = publisher.generate_event_id(run_id, "aircraft_positions", "JFK")

    assert first != second


def test_successful_publish(publisher, sample_event, s3, kinesis):
    result = publisher.publish(**sample_event)

    s3.put_object.assert_called_once()
    kinesis.put_record.assert_called_once()

    assert result["record_count"] == 1
    assert result["dataset"] == "aircraft_positions"
    assert result["sequence_number"] == "123456789"


def test_payload_checksum(publisher, sample_event, s3, kinesis):
    publisher.publish(**sample_event)

    body = s3.put_object.call_args.kwargs["Body"]

    event = json.loads(kinesis.put_record.call_args.kwargs["Data"])

    expected = hashlib.sha256(body).hexdigest()

    assert event["payload"]["sha256"] == expected
    assert event["payload"]["size_bytes"] == len(body)


def test_s3_encryption(publisher, sample_event, s3):
    publisher.publish(**sample_event)

    arguments = s3.put_object.call_args.kwargs

    assert arguments["ServerSideEncryption"] == "AES256"


def test_event_schema(publisher, sample_event, kinesis):
    result = publisher.publish(**sample_event)

    event = json.loads(kinesis.put_record.call_args.kwargs["Data"])

    assert event["schema_version"] == "1.0.0"
    assert event["event_id"] == result["event_id"]
    assert event["run_id"] == sample_event["run_id"]
    assert event["ingestion_date"] == "2026-12-19"
    assert event["record_count"] == 1


def test_invalid_dataset(publisher, sample_event, s3):
    sample_event["dataset"] = "invalid_dataset"

    with pytest.raises(ValueError):
        publisher.publish(**sample_event)

    s3.put_object.assert_not_called()


def test_airlabs_storage_disabled(publisher, sample_event, s3):
    sample_event["dataset"] = "flight_routes"
    sample_event["provider"] = "airlabs"

    with pytest.raises(PermissionError):
        publisher.publish(**sample_event)

    s3.put_object.assert_not_called()


def test_negative_record_count(publisher, sample_event):
    sample_event["record_count"] = -1

    with pytest.raises(ValueError):
        publisher.publish(**sample_event)


def test_s3_failure_prevents_stream_publish(publisher, sample_event, s3, kinesis):
    s3.put_object.side_effect = RuntimeError("S3 unavailable")

    with pytest.raises(RuntimeError):
        publisher.publish(**sample_event)

    kinesis.put_record.assert_not_called()
