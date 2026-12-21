"""Unit tests for dashboard publication."""

import json
from copy import deepcopy
from unittest.mock import MagicMock, patch

import pytest
from botocore.exceptions import ClientError

from src.publishing.config import PublisherConfig
from src.publishing.publisher import DashboardPublisher, normalize_row
from src.publishing.queries import build_queries
from src.publishing.validation import validate_snapshot


@pytest.fixture
def snapshot():
    return {
        "schema_version": "1.0",
        "execution_id": "test-execution",
        "generated_at": "2026-12-21T10:00:00+00:00",
        "data": {
            "overview": {
                "metrics": {
                    "aircraft_observed": 2,
                    "airborne": 1,
                    "grounded": 1,
                    "unknown_status": 0,
                },
            },
            "radar": {
                "positions": [
                    {
                        "icao24": "001234",
                        "latitude": 22.5,
                        "longitude": 75.5,
                    },
                    {
                        "icao24": "001235",
                        "latitude": 51.5,
                        "longitude": -0.1,
                    },
                ],
                "trajectories": [],
                "routes": [],
                "airports": [],
            },
            "aircraft": {},
            "traffic": {},
            "regions": {},
            "operations": {},
            "pipeline": {
                "started_at": "2026-12-21T09:00:00+00:00",
                "publisher_queries": 18,
                "publisher_bytes_scanned": 1024,
            },
            "documentation": {},
        },
    }


@pytest.fixture
def publisher(monkeypatch):
    monkeypatch.setenv("PUBLICATION_ENABLED", "true")

    instance = DashboardPublisher(
        config=PublisherConfig(
            environment="dev",
            region="ap-southeast-2",
            data_bucket="test-data",
            dashboard_bucket="test-dashboard",
        ),
        executor=MagicMock(),
        s3_client=MagicMock(),
    )

    instance.s3.head_object.side_effect = ClientError(
        {"Error": {"Code": "404", "Message": "Not found"}},
        "HeadObject",
    )

    return instance


@pytest.mark.parametrize(
    ("field", "value", "expected"),
    [
        ("icao24", "001234", "001234"),
        ("on_ground", "true", True),
        ("on_ground", "false", False),
        ("is_monitored", "true", True),
        ("aircraft_count", "100", 100),
        ("latitude", "22.5", 22.5),
        ("longitude", "-75.5", -75.5),
        ("altitude_ft", "35000", 35000.0),
        ("altitude_ft", "NaN", None),
        ("altitude_ft", "Infinity", None),
        ("altitude_ft", None, None),
        ("ground_speed_knots", "450.123456", 450.12346),
    ],
)
def test_normalization(field, value, expected):
    assert normalize_row({field: value})[field] == expected


def test_invalid_boolean():
    with pytest.raises(ValueError, match="Invalid boolean"):
        normalize_row({"on_ground": "invalid"})


def test_query_count():
    queries = build_queries("aeriq_dev_gold", "a" * 32)
    assert len(queries) == 18


def test_queries_pin_gold_run():
    run_id = "a" * 32
    queries = build_queries("aeriq_dev_gold", run_id)

    for query in queries.values():
        assert run_id in query


@pytest.mark.parametrize(
    "run_id",
    ["", "invalid", "a" * 31, "a" * 33, "a" * 31 + ";"],
)
def test_invalid_gold_run(run_id):
    with pytest.raises(ValueError, match="Invalid Gold run ID"):
        build_queries("aeriq_dev_gold", run_id)


def test_invalid_database():
    with pytest.raises(ValueError, match="Invalid Gold database"):
        build_queries("invalid_database", "a" * 32)


def test_valid_snapshot(snapshot):
    payload = validate_snapshot(snapshot)

    assert isinstance(payload, bytes)
    assert json.loads(payload) == snapshot


def test_invalid_schema(snapshot):
    snapshot["schema_version"] = "2.0"

    with pytest.raises(ValueError, match="schema version"):
        validate_snapshot(snapshot)


def test_invalid_execution_id(snapshot):
    snapshot["execution_id"] = "../invalid"

    with pytest.raises(ValueError, match="execution ID"):
        validate_snapshot(snapshot)


def test_missing_section(snapshot):
    del snapshot["data"]["radar"]

    with pytest.raises(ValueError, match="Missing dashboard sections"):
        validate_snapshot(snapshot)


def test_invalid_data_type(snapshot):
    snapshot["data"] = []

    with pytest.raises(TypeError, match="Invalid dashboard data"):
        validate_snapshot(snapshot)


def test_invalid_timestamp(snapshot):
    snapshot["generated_at"] = "2026-12-21T10:00:00"

    with pytest.raises(ValueError, match="timezone"):
        validate_snapshot(snapshot)


def test_aircraft_count_reconciliation(snapshot):
    snapshot["data"]["overview"]["metrics"]["airborne"] = 10

    with pytest.raises(ValueError, match="reconciliation"):
        validate_snapshot(snapshot)


def test_duplicate_aircraft(snapshot):
    positions = snapshot["data"]["radar"]["positions"]
    positions[1]["icao24"] = positions[0]["icao24"]

    with pytest.raises(ValueError, match="Duplicate"):
        validate_snapshot(snapshot)


def test_invalid_latitude(snapshot):
    snapshot["data"]["radar"]["positions"][0]["latitude"] = 100

    with pytest.raises(ValueError, match="coordinates"):
        validate_snapshot(snapshot)


def test_invalid_longitude(snapshot):
    snapshot["data"]["radar"]["positions"][0]["longitude"] = 200

    with pytest.raises(ValueError, match="coordinates"):
        validate_snapshot(snapshot)


def test_empty_positions(snapshot):
    snapshot["data"]["radar"]["positions"] = []

    with pytest.raises(ValueError, match="No aircraft positions"):
        validate_snapshot(snapshot)


def test_snapshot_size_limit(snapshot):
    snapshot["data"]["documentation"]["large"] = "x" * (5 * 1024**2)

    with pytest.raises(ValueError, match="size limit"):
        validate_snapshot(snapshot)


def test_successful_publication(publisher, snapshot):
    with patch.object(
        publisher,
        "build_snapshot",
        return_value=snapshot,
    ):
        result = publisher.publish("test-execution")

    assert result["status"] == "SUCCESS"
    assert publisher.s3.put_object.call_count == 2

    calls = publisher.s3.put_object.call_args_list

    assert calls[0].kwargs["Key"] == (
        "snapshots/history/execution_id=test-execution/dashboard.json"
    )

    assert calls[1].kwargs["Key"] == (
        "snapshots/latest/dashboard.json"
    )

    assert calls[1].kwargs["ServerSideEncryption"] == "AES256"

    assert calls[0].kwargs["Body"] == calls[1].kwargs["Body"]


def test_invalid_snapshot_prevents_publication(publisher, snapshot):
    invalid = deepcopy(snapshot)
    invalid["schema_version"] = "invalid"

    with (
        patch.object(
            publisher,
            "build_snapshot",
            return_value=invalid,
        ),
        pytest.raises(ValueError, match="schema version"),
    ):
        publisher.publish("test-execution")

    publisher.s3.put_object.assert_not_called()


def test_archive_failure_prevents_latest(publisher, snapshot):
    publisher.s3.put_object.side_effect = RuntimeError(
        "Archive write failed"
    )

    with (
        patch.object(
            publisher,
            "build_snapshot",
            return_value=snapshot,
        ),
        pytest.raises(RuntimeError, match="Archive write failed"),
    ):
        publisher.publish("test-execution")

    assert publisher.s3.put_object.call_count == 1


def test_query_failure_prevents_publication(publisher):
    with (
        patch.object(
            publisher,
            "build_snapshot",
            side_effect=RuntimeError("Athena failed"),
        ),
        pytest.raises(RuntimeError, match="Athena failed"),
    ):
        publisher.publish("test-execution")

    publisher.s3.put_object.assert_not_called()


def test_failed_gold_gate(publisher):
    manager = MagicMock()

    manager.read.side_effect = [
        {
            "processing_run_id": "a" * 32,
            "status": "FAILED",
        },
        {},
        {"execution_id": "test-execution"},
    ]

    with (
        patch(
            "src.publishing.publisher.ManifestManager",
            return_value=manager,
        ),
        pytest.raises(ValueError, match="Gold publication gate"),
    ):
        publisher.build_snapshot("test-execution")

    publisher.executor.query.assert_not_called()
    publisher.s3.put_object.assert_not_called()


def test_publication_disabled(publisher, monkeypatch):
    monkeypatch.setenv("PUBLICATION_ENABLED", "false")

    with pytest.raises(PermissionError, match="disabled"):
        publisher.publish("test-execution")

    publisher.executor.query.assert_not_called()
    publisher.s3.put_object.assert_not_called()


def test_first_publication_condition(publisher, snapshot):
    condition = publisher.latest_write_condition(snapshot)

    assert condition == {"IfNoneMatch": "*"}


def test_newer_snapshot_condition(publisher, snapshot):
    publisher.s3.head_object.side_effect = None
    publisher.s3.head_object.return_value = {
        "ETag": '"existing-etag"',
        "Metadata": {
            "execution-started-at": "2026-12-20T09:00:00+00:00",
        },
    }

    assert publisher.latest_write_condition(snapshot) == {
        "IfMatch": '"existing-etag"',
    }


def test_stale_snapshot_rejected(publisher, snapshot):
    publisher.s3.head_object.side_effect = None
    publisher.s3.head_object.return_value = {
        "ETag": '"existing-etag"',
        "Metadata": {
            "execution-started-at": "2026-12-22T09:00:00+00:00",
        },
    }

    with (
        patch.object(
            publisher,
            "build_snapshot",
            return_value=snapshot,
        ),
        pytest.raises(ValueError, match="Stale dashboard"),
    ):
        publisher.publish("test-execution")

    publisher.s3.put_object.assert_not_called()


def test_missing_snapshot_timestamp(publisher, snapshot):
    publisher.s3.head_object.side_effect = None
    publisher.s3.head_object.return_value = {
        "ETag": '"existing-etag"',
        "Metadata": {},
    }

    with pytest.raises(ValueError, match="timestamp missing"):
        publisher.latest_write_condition(snapshot)


def test_concurrent_publication_conflict(publisher, snapshot):
    publisher.s3.put_object.side_effect = [
        {},
        ClientError(
            {
                "Error": {
                    "Code": "PreconditionFailed",
                    "Message": "Snapshot changed",
                },
            },
            "PutObject",
        ),
    ]

    with (
        patch.object(
            publisher,
            "build_snapshot",
            return_value=snapshot,
        ),
        pytest.raises(ClientError, match="PreconditionFailed"),
    ):
        publisher.publish("test-execution")

    assert publisher.s3.put_object.call_count == 2

    assert publisher.s3.put_object.call_args.kwargs[
        "IfNoneMatch"
    ] == "*"
