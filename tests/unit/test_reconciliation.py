"""Unit tests for ingestion reconciliation."""

from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from src.orchestration.reconciliation import IngestionReconciler


@pytest.fixture
def reconciler():
    resource = MagicMock()

    return IngestionReconciler(
        table_name="test-pipeline-runs",
        dynamodb_resource=resource,
    )


@pytest.fixture
def completed_run():
    return {
        "run_id": "run-123",
        "producer_status": "SUCCESS",
        "consumer_status": "SUCCESS",
        "expected_events": Decimal(2),
        "expected_event_ids": ["event-1", "event-2"],
        "processed_events": Decimal(2),
        "processed_event_ids": {"event-1", "event-2"},
        "reported_records": Decimal(200),
        "processed_records": Decimal(200),
        "payload_bytes": Decimal(5000),
        "processed_payload_bytes": Decimal(5000),
    }


def reconcile(reconciler, item):
    reconciler.table.get_item.return_value = {
        "Item": item,
    }

    return reconciler.reconcile("run-123")


def test_consistent_read(reconciler):
    reconciler.table.get_item.return_value = {}

    reconciler.get_run("run-123")

    reconciler.table.get_item.assert_called_once_with(
        Key={"run_id": "run-123"},
        ConsistentRead=True,
    )


def test_missing_run(reconciler):
    reconciler.table.get_item.return_value = {}

    result = reconciler.reconcile("run-123")

    assert result["status"] == "PENDING"
    assert result["reason"] == "RUN_NOT_FOUND"


def test_successful_reconciliation(reconciler, completed_run):
    result = reconcile(reconciler, completed_run)

    assert result["status"] == "SUCCESS"
    assert result["reason"] == "ALL_EVENTS_RECONCILED"
    assert result["processed_events"] == 2
    assert result["processed_records"] == 200
    assert result["processed_payload_bytes"] == 5000
    assert result["missing_events"] == 0
    assert result["partial_ingestion"] is False


def test_partial_ingestion(reconciler, completed_run):
    completed_run["producer_status"] = "PARTIAL"

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "SUCCESS"
    assert result["partial_ingestion"] is True


def test_producer_consumer_race(reconciler, completed_run):
    completed_run.pop("consumer_status")

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "SUCCESS"


def test_stale_consumer_status(reconciler, completed_run):
    completed_run["consumer_status"] = "PENDING"

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "SUCCESS"


def test_producer_failed(reconciler, completed_run):
    completed_run["producer_status"] = "FAILED"

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "FAILED"
    assert result["reason"] == "PRODUCER_FAILED"


def test_producer_running(reconciler, completed_run):
    completed_run["producer_status"] = "RUNNING"

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "PENDING"
    assert result["reason"] == "PRODUCER_NOT_COMPLETE"


def test_pending_consumer(reconciler, completed_run):
    completed_run.update({
        "processed_events": Decimal(1),
        "processed_event_ids": {"event-1"},
        "processed_records": Decimal(100),
        "processed_payload_bytes": Decimal(2500),
    })

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "PENDING"
    assert result["missing_event_ids"] == ["event-2"]


def test_consumer_not_started(reconciler, completed_run):
    for field in (
        "processed_events",
        "processed_event_ids",
        "processed_records",
        "processed_payload_bytes",
        "consumer_status",
    ):
        completed_run.pop(field)

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "PENDING"
    assert result["processed_events"] == 0
    assert result["missing_events"] == 2


def test_unexpected_event(reconciler, completed_run):
    completed_run["processed_event_ids"] = {
        "event-1",
        "event-3",
    }

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "FAILED"
    assert result["reason"] == "UNEXPECTED_EVENTS"
    assert result["unexpected_event_ids"] == ["event-3"]


def test_producer_event_count_mismatch(
    reconciler,
    completed_run,
):
    completed_run["expected_events"] = Decimal(3)

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "FAILED"
    assert result["reason"] == "PRODUCER_EVENT_COUNT_MISMATCH"


def test_consumer_event_count_mismatch(
    reconciler,
    completed_run,
):
    completed_run["processed_events"] = Decimal(3)

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "FAILED"
    assert result["reason"] == "CONSUMER_EVENT_COUNT_MISMATCH"


def test_record_count_mismatch(reconciler, completed_run):
    completed_run["processed_records"] = Decimal(199)

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "FAILED"
    assert result["reason"] == "RECORD_COUNT_MISMATCH"


def test_payload_bytes_mismatch(reconciler, completed_run):
    completed_run["processed_payload_bytes"] = Decimal(4999)

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "FAILED"
    assert result["reason"] == "PAYLOAD_BYTES_MISMATCH"


@pytest.mark.parametrize(
    "field,value",
    [
        ("processed_records", Decimal(201)),
        ("processed_payload_bytes", Decimal(5001)),
    ],
)
def test_consumer_totals_exceeded(
    reconciler,
    completed_run,
    field,
    value,
):
    completed_run[field] = value

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "FAILED"
    assert result["reason"] == "CONSUMER_TOTALS_EXCEEDED"


def test_no_expected_events(reconciler, completed_run):
    completed_run["expected_events"] = Decimal(0)
    completed_run["expected_event_ids"] = []

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "FAILED"
    assert result["reason"] == "NO_EXPECTED_EVENTS"


@pytest.mark.parametrize(
    "value",
    [
        -1,
        True,
        "2",
        Decimal("1.5"),
        Decimal("NaN"),
        Decimal("Infinity"),
        None,
    ],
)
def test_invalid_counter(
    reconciler,
    completed_run,
    value,
):
    completed_run["expected_events"] = value

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "FAILED"
    assert result["reason"] == "INVALID_INGESTION_STATE"


def test_duplicate_expected_ids(reconciler, completed_run):
    completed_run["expected_event_ids"] = [
        "event-1",
        "event-1",
    ]

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "FAILED"
    assert result["reason"] == "INVALID_INGESTION_STATE"


@pytest.mark.parametrize(
    "value",
    [
        "event-1",
        None,
        [123],
        [""],
    ],
)
def test_invalid_event_ids(
    reconciler,
    completed_run,
    value,
):
    completed_run["expected_event_ids"] = value

    result = reconcile(reconciler, completed_run)

    assert result["status"] == "FAILED"
    assert result["reason"] == "INVALID_INGESTION_STATE"


@pytest.mark.parametrize(
    "run_id",
    ["", " ", None, 123],
)
def test_invalid_run_id(reconciler, run_id):
    with pytest.raises(ValueError):
        reconciler.get_run(run_id)

    reconciler.table.get_item.assert_not_called()