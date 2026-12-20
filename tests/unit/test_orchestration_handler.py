"""Unit tests for the orchestration controller."""

from unittest.mock import patch

import pytest

from src.orchestration.handler import lambda_handler


@pytest.fixture
def identity():
    return {
        "execution_arn": (
            "arn:aws:states:ap-southeast-2:123456789012:"
            "execution:aeriq-dev-pipeline:test-execution"
        ),
        "execution_id": "test-execution",
        "run_id": "12345678-1234-1234-1234-123456789012",
        "started_at": "2026-12-20T09:00:00+00:00",
    }


@pytest.fixture
def services(monkeypatch):
    monkeypatch.setenv("EXECUTION_LOCK_TABLE_NAME", "test-locks")
    monkeypatch.setenv("PIPELINE_TABLE_NAME", "test-runs")
    monkeypatch.setenv("DATA_BUCKET", "test-bucket")

    with (
        patch("src.orchestration.handler.ExecutionLock") as lock,
        patch("src.orchestration.handler.IngestionReconciler") as reconciler,
        patch("src.orchestration.handler.ManifestManager") as manifest,
    ):
        lock.return_value.is_owner.return_value = True

        yield (
            lock.return_value,
            reconciler.return_value,
            manifest.return_value,
        )


def test_initialize(identity):
    event = {
        **identity,
        "action": "initialize",
    }

    result = lambda_handler(event, None)

    assert result["execution_id"] == identity["execution_id"]
    assert result["refresh_airports"] is False
    assert result["run_id"] == lambda_handler(event, None)["run_id"]


def test_initialize_invalid_id(identity):
    with pytest.raises(ValueError):
        lambda_handler(
            {
                **identity,
                "action": "initialize",
                "execution_id": "../invalid",
            },
            None,
        )


def test_initialize_invalid_refresh(identity):
    with pytest.raises(TypeError):
        lambda_handler(
            {
                **identity,
                "action": "initialize",
                "refresh_airports": "true",
            },
            None,
        )


@pytest.mark.parametrize("acquired", [True, False])
def test_acquire_lock(identity, services, acquired):
    lock, _, _ = services
    lock.acquire.return_value = acquired

    result = lambda_handler(
        {**identity, "action": "acquire_lock"},
        None,
    )

    assert result["acquired"] is acquired
    assert result["status"] == ("SUCCESS" if acquired else "BUSY")

    lock.acquire.assert_called_once_with(identity["execution_arn"])


def test_reject_non_owner(identity, services):
    lock, _, manifest = services
    lock.is_owner.return_value = False

    with pytest.raises(RuntimeError):
        lambda_handler(
            {**identity, "action": "finalize"},
            None,
        )

    manifest.write.assert_not_called()


@pytest.mark.parametrize("status", ["SUCCESS", "PENDING", "FAILED"])
def test_reconcile(identity, services, status):
    _, reconciler, _ = services

    reconciler.reconcile.return_value = {
        "status": status,
    }

    result = lambda_handler(
        {
            **identity,
            "action": "reconcile_ingestion",
            "deadline": "9999-12-31T23:59:59+00:00",
        },
        None,
    )

    assert result["status"] == status

    reconciler.reconcile.assert_called_once_with(
        identity["run_id"],
    )


def test_reconciliation_timeout(identity, services):
    _, reconciler, _ = services

    result = lambda_handler(
        {
            **identity,
            "action": "reconcile_ingestion",
            "deadline": "2000-01-01T00:00:00+00:00",
        },
        None,
    )

    assert result["status"] == "FAILED"
    assert result["reason"] == "RECONCILIATION_TIMEOUT"

    reconciler.reconcile.assert_not_called()


@pytest.mark.parametrize(
    ("action", "status"),
    [
        ("record_progress", "RUNNING"),
        ("finalize", "SUCCESS"),
        ("finalize", "FAILED"),
    ],
)
def test_write_manifest(identity, services, action, status):
    _, _, manifest = services

    manifest.write.return_value = "s3://test-bucket/execution.json"

    result = lambda_handler(
        {
            **identity,
            "action": action,
            "status": status,
            "stage": "test-stage",
        },
        None,
    )

    filename, report = manifest.write.call_args.args

    assert filename == "execution.json"
    assert report["status"] == status
    assert report["execution_id"] == identity["execution_id"]
    assert result["status"] == "SUCCESS"


def test_release_lock(identity, services):
    lock, _, _ = services
    lock.release.return_value = True

    result = lambda_handler(
        {
            **identity,
            "action": "release_lock",
            "safe_to_release": True,
        },
        None,
    )

    assert result["released"] is True
    lock.release.assert_called_once_with(identity["execution_arn"])


def test_reject_unsafe_release(identity, services):
    lock, _, _ = services

    with pytest.raises(RuntimeError):
        lambda_handler(
            {
                **identity,
                "action": "release_lock",
                "safe_to_release": False,
            },
            None,
        )

    lock.release.assert_not_called()


def test_unknown_action(identity, services):
    with pytest.raises(ValueError):
        lambda_handler(
            {**identity, "action": "unknown"},
            None,
        )