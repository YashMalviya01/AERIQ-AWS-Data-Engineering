"""Unit tests for Athena query execution."""

from unittest.mock import MagicMock

import pytest

from src.processing.athena import query_executor
from src.processing.runtime.deadline import DEADLINE_ENV_VAR


@pytest.fixture
def executor(monkeypatch):

    monkeypatch.delenv(
        DEADLINE_ENV_VAR,
        raising=False,
    )

    athena = MagicMock()
    sts = MagicMock()

    sts.get_caller_identity.return_value = {
        "Account": "123456789012",
    }

    session = MagicMock()

    session.client.side_effect = {
        "athena": athena,
        "sts": sts,
    }.__getitem__ if False else (
        lambda service, **kwargs: {
            "athena": athena,
            "sts": sts,
        }[service]
    )

    monkeypatch.setattr(
        query_executor.boto3,
        "Session",
        lambda **kwargs: session,
    )

    athena.start_query_execution.return_value = {
        "QueryExecutionId": "query-123",
    }

    instance = query_executor.AthenaQueryExecutor(
        bucket="test-bucket",
        poll_interval=0.01,
        timeout=10,
    )

    return instance


def query_response(state):

    return {
        "QueryExecution": {
            "Status": {
                "State": state,
                "StateChangeReason": "Test reason",
            },
            "Statistics": {
                "DataScannedInBytes": 1024,
                "EngineExecutionTimeInMillis": 100,
                "TotalExecutionTimeInMillis": 150,
            },
            "ResultConfiguration": {
                "OutputLocation": "s3://test-bucket/results/",
            },
        },
    }


def test_successful_query(executor):

    executor.client.get_query_execution.return_value = (
        query_response("SUCCEEDED")
    )

    result = executor.execute("SELECT 1")

    assert result["status"] == "SUCCEEDED"
    assert result["query_id"] == "query-123"
    assert result["bytes_scanned"] == 1024

    executor.client.stop_query_execution.assert_not_called()


def test_running_then_successful(executor):

    executor.client.get_query_execution.side_effect = [
        query_response("QUEUED"),
        query_response("RUNNING"),
        query_response("SUCCEEDED"),
    ]

    result = executor.execute("SELECT 1")

    assert result["status"] == "SUCCEEDED"

    assert (
        executor.client.get_query_execution.call_count == 3
    )


@pytest.mark.parametrize(
    "state",
    ["FAILED", "CANCELLED"],
)
def test_terminal_failure(executor, state):

    executor.client.get_query_execution.return_value = (
        query_response(state)
    )

    with pytest.raises(RuntimeError, match=state):
        executor.execute("SELECT 1")

    executor.client.stop_query_execution.assert_not_called()


def test_expired_deadline_prevents_submission(
    executor,
    monkeypatch,
):

    monkeypatch.setenv(
        DEADLINE_ENV_VAR,
        "0",
    )

    with pytest.raises(TimeoutError):
        executor.execute("SELECT 1")

    executor.client.start_query_execution.assert_not_called()


def test_query_timeout_requests_cancellation(
    executor,
    monkeypatch,
):

    clock = [100.0]

    monkeypatch.setattr(
        query_executor.time,
        "monotonic",
        lambda: clock[0],
    )

    def advance_clock(seconds):

        clock[0] += seconds

    monkeypatch.setattr(
        query_executor.time,
        "sleep",
        advance_clock,
    )

    executor.timeout = 2
    executor.poll_interval = 1

    executor.client.get_query_execution.return_value = (
        query_response("RUNNING")
    )

    with pytest.raises(TimeoutError):
        executor.execute("SELECT 1")

    executor.client.stop_query_execution.assert_called_once_with(
        QueryExecutionId="query-123",
    )


def test_polling_failure_requests_cancellation(executor):

    executor.client.get_query_execution.side_effect = (
        RuntimeError("Polling failed")
    )

    with pytest.raises(RuntimeError, match="Polling failed"):
        executor.execute("SELECT 1")

    executor.client.stop_query_execution.assert_called_once_with(
        QueryExecutionId="query-123",
    )


def test_submission_failure(executor):

    executor.client.start_query_execution.side_effect = (
        RuntimeError("Submission failed")
    )

    with pytest.raises(RuntimeError, match="Submission failed"):
        executor.execute("SELECT 1")

    executor.client.stop_query_execution.assert_not_called()


def test_cancellation_success(executor):

    assert executor.cancel_query("query-123") is True


def test_cancellation_failure(executor):

    executor.client.stop_query_execution.side_effect = (
        RuntimeError("Cancellation failed")
    )

    assert executor.cancel_query("query-123") is False


def test_cancellation_failure_preserves_original_error(
    executor,
):

    executor.client.get_query_execution.side_effect = (
        RuntimeError("Original polling failure")
    )

    executor.client.stop_query_execution.side_effect = (
        RuntimeError("Cancellation failed")
    )

    with pytest.raises(
        RuntimeError,
        match="Original polling failure",
    ):
        executor.execute("SELECT 1")


def test_fetch_results(executor):

    paginator = executor.client.get_paginator.return_value

    paginator.paginate.return_value = [
        {
            "ResultSet": {
                "ResultSetMetadata": {
                    "ColumnInfo": [
                        {"Name": "project"},
                        {"Name": "status"},
                    ],
                },
                "Rows": [
                    {
                        "Data": [
                            {"VarCharValue": "project"},
                            {"VarCharValue": "status"},
                        ],
                    },
                    {
                        "Data": [
                            {"VarCharValue": "AERIQ"},
                            {"VarCharValue": "SUCCESS"},
                        ],
                    },
                ],
            },
        },
        {
            "ResultSet": {
                "Rows": [
                    {
                        "Data": [
                            {"VarCharValue": "AERIQ"},
                            {},
                        ],
                    },
                ],
            },
        },
    ]

    rows = executor.fetch_results("query-123")

    assert rows == [
        {
            "project": "AERIQ",
            "status": "SUCCESS",
        },
        {
            "project": "AERIQ",
            "status": None,
        },
    ]


def test_fetch_results_expired_deadline(
    executor,
    monkeypatch,
):

    monkeypatch.setenv(
        DEADLINE_ENV_VAR,
        "0",
    )

    with pytest.raises(TimeoutError):
        executor.fetch_results("query-123")

    executor.client.get_paginator.assert_not_called()