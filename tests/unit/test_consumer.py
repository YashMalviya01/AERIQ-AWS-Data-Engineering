"""Unit tests for AERIQ SQS consumer components."""

import hashlib
import io
import json
from copy import deepcopy
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch
from uuid import NAMESPACE_URL, uuid4, uuid5

import pytest
from botocore.exceptions import ClientError

from src.streaming.consumer.event_validator import (
    EventValidationError,
    validate_event,
)
from src.streaming.consumer.handler import lambda_handler
from src.streaming.consumer.payload_processor import (
    PayloadConflictError,
    PayloadProcessor,
    PayloadValidationError,
)
from src.streaming.consumer.settings import (
    Settings,
    load_settings,
)
from src.streaming.consumer.state_manager import StateManager

MODULE = "src.streaming.consumer"


@pytest.fixture
def settings():
    return Settings(
        environment="dev",
        region="ap-southeast-2",
        data_bucket="test-data-lake",
        pipeline_table="test-pipeline-runs",
        aircraft_state_table="test-aircraft-state",
        max_payload_bytes=52428800,
        aircraft_state_ttl_seconds=86400,
        airlabs_storage_allowed=False,
    )


@pytest.fixture
def environment(monkeypatch):
    values = {
        "ENVIRONMENT": "dev",
        "AWS_REGION": "ap-southeast-2",
        "DATA_BUCKET": "test-data-lake",
        "PIPELINE_TABLE_NAME": "test-pipeline-runs",
        "AIRCRAFT_STATE_TABLE_NAME": "test-aircraft-state",
        "MAX_PAYLOAD_BYTES": "52428800",
        "AIRCRAFT_STATE_TTL_SECONDS": "86400",
        "AIRLABS_STORAGE_ALLOWED": "false",
    }

    for key, value in values.items():
        monkeypatch.setenv(key, value)

    return values


@pytest.fixture
def raw_payload():
    return {
        "ac": [
            {
                "hex": "407131",
                "lat": 51.78,
                "lon": -6.56,
                "seen_pos": 0.1,
                "flight": "BAW123",
                "r": "G-TEST",
                "t": "A320",
                "alt_baro": 35000,
                "gs": 450,
                "track": 90,
            }
        ]
    }


@pytest.fixture
def body(raw_payload):
    return json.dumps(
        raw_payload,
        separators=(",", ":"),
    ).encode("utf-8")


@pytest.fixture
def sample_event(settings, body):
    run_id = str(uuid4())
    dataset = "aircraft_positions"
    source_id = "LHR"

    event_id = str(
        uuid5(
            NAMESPACE_URL,
            f"aeriq:{run_id}:{dataset}:{source_id}",
        )
    )

    checksum = hashlib.sha256(body).hexdigest()

    timestamp = datetime.now(UTC)
    date = timestamp.date().isoformat()

    return {
        "schema_version": "1.0.0",
        "event_type": "aviation.raw.ingested",
        "event_id": event_id,
        "run_id": run_id,
        "dataset": dataset,
        "provider": "adsb",
        "source_id": source_id,
        "ingested_at": timestamp.isoformat(),
        "ingestion_date": date,
        "record_count": 1,
        "payload": {
            "bucket": settings.data_bucket,
            "key": (
                f"staging/ingestion/dataset={dataset}/"
                f"ingestion_date={date}/"
                f"run_id={run_id}/"
                f"{event_id}-{checksum}.json"
            ),
            "bronze_key": (
                f"bronze/{dataset}/"
                f"ingestion_date={date}/"
                f"run_id={run_id}/"
                f"{event_id}.json"
            ),
            "content_type": "application/json",
            "size_bytes": len(body),
            "sha256": checksum,
        },
    }


@pytest.fixture
def s3(body):
    client = MagicMock()

    client.get_object.return_value = {
        "Body": io.BytesIO(body),
        "ContentLength": len(body),
    }

    return client


@pytest.fixture
def processor(settings, s3):
    return PayloadProcessor(
        settings,
        s3_client=s3,
    )


@pytest.fixture
def dynamodb():
    return MagicMock()


@pytest.fixture
def state(settings, dynamodb):
    return StateManager(
        settings,
        dynamodb_client=dynamodb,
    )


def aws_error(code):
    return ClientError(
        {
            "Error": {
                "Code": code,
                "Message": "Test error",
            }
        },
        "TestOperation",
    )


# ============================================================
# CONFIGURATION TESTS
# ============================================================


def test_consumer_settings(environment):
    result = load_settings()

    assert result.environment == "dev"
    assert result.region == "ap-southeast-2"
    assert result.data_bucket == "test-data-lake"
    assert result.max_payload_bytes == 52428800
    assert result.aircraft_state_ttl_seconds == 86400
    assert result.airlabs_storage_allowed is False


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("ENVIRONMENT", "production"),
        ("MAX_PAYLOAD_BYTES", "0"),
        ("MAX_PAYLOAD_BYTES", "52428801"),
        ("MAX_PAYLOAD_BYTES", "invalid"),
        ("AIRCRAFT_STATE_TTL_SECONDS", "0"),
        ("AIRLABS_STORAGE_ALLOWED", "yes"),
        ("DATA_BUCKET", ""),
    ],
)
def test_invalid_consumer_settings(
    environment,
    monkeypatch,
    key,
    value,
):
    monkeypatch.setenv(key, value)

    with pytest.raises(ValueError):
        load_settings()


def test_missing_consumer_environment(
    environment,
    monkeypatch,
):
    monkeypatch.delenv("PIPELINE_TABLE_NAME")

    with pytest.raises(KeyError):
        load_settings()


# ============================================================
# EVENT VALIDATION TESTS
# ============================================================


def test_valid_event(settings, sample_event):
    result = validate_event(
        json.dumps(sample_event),
        settings,
    )

    assert result == sample_event


@pytest.mark.parametrize(
    "message",
    [None, 123, "invalid", "[]", "{}"],
)
def test_invalid_message(settings, message):
    with pytest.raises(EventValidationError):
        validate_event(message, settings)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("schema_version", "2.0.0"),
        ("event_type", "unknown"),
        ("event_id", "invalid"),
        ("event_id", str(uuid4())),
        ("run_id", "invalid"),
        ("dataset", "unknown"),
        ("provider", "unknown"),
        ("source_id", "../invalid"),
        ("ingested_at", "invalid"),
        ("ingested_at", "2026-12-19T12:00:00"),
        ("ingestion_date", "2000-01-01"),
        ("record_count", -1),
        ("record_count", True),
        ("payload", []),
    ],
)
def test_invalid_event_fields(
    settings,
    sample_event,
    field,
    value,
):
    sample_event[field] = value

    with pytest.raises(EventValidationError):
        validate_event(
            json.dumps(sample_event),
            settings,
        )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("bucket", "unauthorized-bucket"),
        ("size_bytes", 0),
        ("size_bytes", 52428801),
        ("size_bytes", True),
        ("sha256", "invalid"),
        ("content_type", "text/html"),
        ("key", "unauthorized/path.json"),
        ("bronze_key", "gold/unauthorized.json"),
    ],
)
def test_invalid_payload_metadata(
    settings,
    sample_event,
    field,
    value,
):
    sample_event["payload"][field] = value

    with pytest.raises(EventValidationError):
        validate_event(
            json.dumps(sample_event),
            settings,
        )


def test_missing_payload_metadata(settings, sample_event):
    del sample_event["payload"]["sha256"]

    with pytest.raises(EventValidationError):
        validate_event(
            json.dumps(sample_event),
            settings,
        )


def test_airlabs_event_blocked(settings, sample_event):
    sample_event["dataset"] = "flight_routes"
    sample_event["provider"] = "airlabs"

    with pytest.raises(
        EventValidationError,
        match="AirLabs storage is disabled",
    ):
        validate_event(
            json.dumps(sample_event),
            settings,
        )


# ============================================================
# PAYLOAD PROCESSOR TESTS
# ============================================================


def test_successful_payload_processing(
    processor,
    sample_event,
    s3,
    body,
):
    result = processor.process(sample_event)

    assert result["record_count"] == 1
    assert result["bronze_created"] is True
    assert result["payload_size_bytes"] == len(body)

    arguments = s3.put_object.call_args.kwargs

    assert arguments["Body"] == body
    assert arguments["IfNoneMatch"] == "*"
    assert arguments["ServerSideEncryption"] == "AES256"

    assert arguments["Key"] == (sample_event["payload"]["bronze_key"])


def test_payload_checksum_mismatch(
    processor,
    sample_event,
    s3,
):
    sample_event["payload"]["sha256"] = "0" * 64

    with pytest.raises(
        PayloadValidationError,
        match="checksum",
    ):
        processor.process(sample_event)

    s3.put_object.assert_not_called()


def test_payload_size_mismatch(
    processor,
    sample_event,
    s3,
):
    sample_event["payload"]["size_bytes"] += 1

    with pytest.raises(
        PayloadValidationError,
        match="length mismatch",
    ):
        processor.process(sample_event)

    s3.put_object.assert_not_called()


def test_oversized_payload(
    processor,
    sample_event,
    s3,
):
    s3.get_object.return_value["ContentLength"] = 52428801

    with pytest.raises(
        PayloadValidationError,
        match="maximum size",
    ):
        processor.read_payload(sample_event)


def test_truncated_payload(
    processor,
    sample_event,
    s3,
):
    s3.get_object.return_value["Body"] = io.BytesIO(b"short")

    with pytest.raises(
        PayloadValidationError,
        match="byte size mismatch",
    ):
        processor.read_payload(sample_event)


@pytest.mark.parametrize(
    "body",
    [
        b"invalid",
        b"[]",
        b'{"value":NaN}',
        b"\xff",
    ],
)
def test_invalid_json_payload(processor, body):
    with pytest.raises(PayloadValidationError):
        processor.parse_json(body)


@pytest.mark.parametrize(
    ("dataset", "payload", "count"),
    [
        ("aircraft_positions", {"ac": []}, 0),
        ("aircraft_trajectories", {"trace": [[0, 1, 2, 3]]}, 1),
        ("network_statistics", {"global": {}}, 1),
    ],
)
def test_valid_dataset_structures(
    processor,
    dataset,
    payload,
    count,
):
    _, actual_count = processor.validate_dataset(
        {"dataset": dataset},
        json.dumps(payload).encode(),
    )

    assert actual_count == count


@pytest.mark.parametrize(
    ("dataset", "payload"),
    [
        ("aircraft_positions", {}),
        ("aircraft_positions", {"ac": [123]}),
        ("aircraft_trajectories", {}),
        ("aircraft_trajectories", {"trace": [[1]]}),
        ("network_statistics", {}),
        ("flight_routes", {"response": []}),
        ("unknown", {}),
    ],
)
def test_invalid_dataset_structures(
    processor,
    dataset,
    payload,
):
    with pytest.raises(PayloadValidationError):
        processor.validate_dataset(
            {"dataset": dataset},
            json.dumps(payload).encode(),
        )


def test_airport_csv_validation(processor):
    body = (
        b"ident,latitude_deg,longitude_deg,icao_code,iata_code\n"
        b"EGLL,51.47,-0.45,EGLL,LHR\n"
    )

    assert processor.validate_airports(body) == 1


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"ident,name\nEGLL,Heathrow",
        b"ident,latitude_deg,longitude_deg,icao_code,iata_code\n",
        (b"ident,latitude_deg,longitude_deg,icao_code,iata_code\nEGLL,51.47"),
        (
            b"ident,latitude_deg,longitude_deg,icao_code,iata_code\n"
            b",51.47,-0.45,EGLL,LHR"
        ),
        b"\xff",
    ],
)
def test_invalid_airport_csv(processor, body):
    with pytest.raises(PayloadValidationError):
        processor.validate_airports(body)


def test_record_count_mismatch(
    processor,
    sample_event,
    s3,
):
    sample_event["record_count"] = 10

    with pytest.raises(
        PayloadValidationError,
        match="record count mismatch",
    ):
        processor.process(sample_event)

    s3.put_object.assert_not_called()


def test_duplicate_bronze_object(
    processor,
    sample_event,
    s3,
    body,
):
    s3.put_object.side_effect = aws_error("PreconditionFailed")

    s3.head_object.return_value = {
        "ContentLength": len(body),
        "Metadata": {
            "sha256": sample_event["payload"]["sha256"],
            "event-id": sample_event["event_id"],
            "run-id": sample_event["run_id"],
        },
    }

    result = processor.process(sample_event)

    assert result["bronze_created"] is False

    s3.head_object.assert_called_once()


def test_conflicting_bronze_object(
    processor,
    sample_event,
    s3,
):
    s3.put_object.side_effect = aws_error("412")

    s3.head_object.return_value = {
        "ContentLength": 0,
        "Metadata": {},
    }

    with pytest.raises(PayloadConflictError):
        processor.process(sample_event)


def test_s3_permission_failure(
    processor,
    sample_event,
    s3,
):
    s3.put_object.side_effect = aws_error("AccessDenied")

    with pytest.raises(ClientError):
        processor.process(sample_event)


# ============================================================
# DYNAMODB STATE TESTS
# ============================================================


def test_missing_pipeline_run(state, dynamodb):
    dynamodb.get_item.return_value = {}

    with pytest.raises(RuntimeError):
        state.get_run("missing-run")


def test_unprocessed_event(
    state,
    dynamodb,
    sample_event,
):
    dynamodb.get_item.return_value = {
        "Item": {
            "run_id": {"S": sample_event["run_id"]},
        }
    }

    assert state.is_event_processed(sample_event) is False


def test_processed_event(
    state,
    dynamodb,
    sample_event,
):
    identity = f"{sample_event['event_id']}:{sample_event['payload']['sha256']}"

    dynamodb.get_item.return_value = {
        "Item": {
            "processed_event_ids": {"SS": [sample_event["event_id"]]},
            "processed_event_checksums": {"SS": [identity]},
        }
    }

    assert state.is_event_processed(sample_event) is True


def test_processed_event_checksum_conflict(
    state,
    dynamodb,
    sample_event,
):
    dynamodb.get_item.return_value = {
        "Item": {
            "processed_event_ids": {"SS": [sample_event["event_id"]]},
            "processed_event_checksums": {"SS": ["different-checksum"]},
        }
    }

    with pytest.raises(RuntimeError, match="checksum"):
        state.is_event_processed(sample_event)


def test_aircraft_state_update(
    state,
    dynamodb,
    sample_event,
    raw_payload,
):
    result = state.update_aircraft_state(
        sample_event,
        raw_payload,
    )

    assert result["updated"] == 1

    arguments = dynamodb.put_item.call_args.kwargs

    assert arguments["Item"]["icao24"] == {"S": "407131"}

    assert "observed_at < :observed" in (arguments["ConditionExpression"])


def test_stale_aircraft_observation(
    state,
    dynamodb,
    sample_event,
    raw_payload,
):
    dynamodb.put_item.side_effect = aws_error("ConditionalCheckFailedException")

    result = state.update_aircraft_state(
        sample_event,
        raw_payload,
    )

    assert result["updated"] == 0
    assert result["stale"] == 1


def test_invalid_aircraft_observations(
    state,
    dynamodb,
    sample_event,
):
    result = state.update_aircraft_state(
        sample_event,
        {
            "ac": [
                None,
                {},
                {"hex": "invalid"},
                {"hex": "407131", "lat": 100, "lon": 0},
                {"hex": "407131", "lat": 0, "lon": 200},
                {"hex": "407131", "lat": 0, "lon": 0},
            ]
        },
    )

    assert result["skipped"] == 6

    dynamodb.put_item.assert_not_called()


def test_aircraft_state_aws_failure(
    state,
    dynamodb,
    sample_event,
    raw_payload,
):
    dynamodb.put_item.side_effect = aws_error("AccessDenied")

    with pytest.raises(ClientError):
        state.update_aircraft_state(
            sample_event,
            raw_payload,
        )


def test_mark_event_processed(
    state,
    dynamodb,
    sample_event,
):
    result = state.mark_event_processed(
        sample_event,
        {
            "record_count": 1,
            "payload_size_bytes": 100,
        },
    )

    assert result is True

    dynamodb.update_item.assert_called_once()


def test_duplicate_event_registration(
    state,
    dynamodb,
    sample_event,
):
    dynamodb.update_item.side_effect = aws_error("ConditionalCheckFailedException")

    with patch.object(
        state,
        "is_event_processed",
        return_value=True,
    ):
        result = state.mark_event_processed(
            sample_event,
            {
                "record_count": 1,
                "payload_size_bytes": 100,
            },
        )

    assert result is False


def test_running_pipeline(state, dynamodb):
    dynamodb.get_item.return_value = {
        "Item": {
            "producer_status": {"S": "RUNNING"},
        }
    }

    assert state.reconcile_run("test-run") == "PROCESSING"


@pytest.mark.parametrize(
    "status",
    ["SUCCESS", "PARTIAL"],
)
def test_completed_pipeline(
    state,
    dynamodb,
    sample_event,
    status,
):
    event_id = sample_event["event_id"]

    dynamodb.get_item.return_value = {
        "Item": {
            "producer_status": {"S": status},
            "expected_events": {"N": "1"},
            "expected_event_ids": {"L": [{"S": event_id}]},
            "processed_event_ids": {"SS": [event_id]},
        }
    }

    assert state.reconcile_run("test-run") == status

    dynamodb.update_item.assert_called_once()


def test_incomplete_pipeline(
    state,
    dynamodb,
    sample_event,
):
    dynamodb.get_item.return_value = {
        "Item": {
            "producer_status": {"S": "SUCCESS"},
            "expected_events": {"N": "1"},
            "expected_event_ids": {"L": [{"S": sample_event["event_id"]}]},
        }
    }

    assert state.reconcile_run("test-run") == "PROCESSING"

    dynamodb.update_item.assert_not_called()


def test_failed_pipeline(state, dynamodb):
    dynamodb.get_item.return_value = {
        "Item": {
            "producer_status": {"S": "FAILED"},
        }
    }

    assert state.reconcile_run("test-run") == "FAILED"


# ============================================================
# LAMBDA HANDLER TESTS
# ============================================================


@pytest.fixture
def sqs_event(sample_event):
    return {
        "Records": [
            {
                "messageId": "message-1",
                "eventSource": "aws:sqs",
                "body": json.dumps(sample_event),
            }
        ]
    }


@pytest.fixture
def runtime(settings, raw_payload):
    with (
        patch(
            f"{MODULE}.handler.load_settings",
            return_value=settings,
        ),
        patch(f"{MODULE}.handler.PayloadProcessor") as processor_class,
        patch(f"{MODULE}.handler.StateManager") as state_class,
    ):
        processor = processor_class.return_value
        state = state_class.return_value

        processor.process.return_value = {
            "record_count": 1,
            "reported_record_count": 1,
            "record_count_matches": True,
            "payload_size_bytes": 100,
            "bronze_created": True,
            "parsed_payload": raw_payload,
        }

        state.is_event_processed.return_value = False
        state.mark_event_processed.return_value = True
        state.reconcile_run.return_value = "SUCCESS"

        state.update_aircraft_state.return_value = {
            "updated": 1,
            "stale": 0,
            "skipped": 0,
        }

        yield processor, state


def test_successful_consumer(runtime, sqs_event):
    processor, state = runtime

    result = lambda_handler(sqs_event, None)

    assert result == {"batchItemFailures": []}

    processor.process.assert_called_once()
    state.update_aircraft_state.assert_called_once()
    state.mark_event_processed.assert_called_once()


def test_duplicate_consumer_event(runtime, sqs_event):
    processor, state = runtime

    state.is_event_processed.return_value = True

    result = lambda_handler(sqs_event, None)

    assert result == {"batchItemFailures": []}

    processor.process.assert_not_called()
    state.mark_event_processed.assert_not_called()
    state.reconcile_run.assert_called_once()


def test_consumer_partial_batch_failure(
    runtime,
    sqs_event,
):
    processor, _ = runtime

    second_record = deepcopy(sqs_event["Records"][0])
    second_record["messageId"] = "message-2"
    second_record["body"] = "invalid"

    sqs_event["Records"].append(second_record)

    result = lambda_handler(sqs_event, None)

    assert result == {"batchItemFailures": [{"itemIdentifier": "message-2"}]}

    processor.process.assert_called_once()


def test_consumer_processing_failure(
    runtime,
    sqs_event,
):
    processor, state = runtime

    processor.process.side_effect = RuntimeError("S3 unavailable")

    result = lambda_handler(sqs_event, None)

    assert result == {"batchItemFailures": [{"itemIdentifier": "message-1"}]}

    state.mark_event_processed.assert_not_called()


def test_consumer_deadline(runtime, sqs_event):
    processor, _ = runtime

    context = MagicMock()
    context.get_remaining_time_in_millis.return_value = 1000

    result = lambda_handler(sqs_event, context)

    assert result == {"batchItemFailures": [{"itemIdentifier": "message-1"}]}

    processor.process.assert_not_called()


def test_invalid_consumer_invocation():
    with pytest.raises(TypeError):
        lambda_handler([], None)


def test_missing_sqs_records():
    with pytest.raises(TypeError):
        lambda_handler({}, None)


def test_invalid_event_source(runtime, sqs_event):
    sqs_event["Records"][0]["eventSource"] = "unknown"

    result = lambda_handler(sqs_event, None)

    assert result == {"batchItemFailures": [{"itemIdentifier": "message-1"}]}
