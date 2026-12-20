"""AERIQ orchestration Lambda controller."""

import os
import re
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid5

from src.orchestration.execution_lock import ExecutionLock
from src.orchestration.reconciliation import IngestionReconciler
from src.processing.runtime.manifest import ManifestManager


def initialize(event):
    """Generate deterministic pipeline identifiers."""

    execution_arn = event["execution_arn"]
    execution_id = event["execution_id"]

    if not isinstance(execution_arn, str) or not execution_arn:
        raise ValueError("Invalid execution ARN")

    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", execution_id):
        raise ValueError("Invalid execution ID")

    refresh_airports = event.get("refresh_airports", False)

    if not isinstance(refresh_airports, bool):
        raise TypeError("refresh_airports must be boolean")

    started_at = datetime.fromisoformat(event["started_at"])

    return {
        "execution_arn": execution_arn,
        "execution_id": execution_id,
        "run_id": str(uuid5(NAMESPACE_URL, execution_arn)),
        "started_at": started_at.isoformat(),
        "refresh_airports": refresh_airports,
    }


def lambda_handler(event, context):
    """Execute an orchestration control operation."""

    action = event["action"]

    if action == "initialize":
        return initialize(event)

    execution_arn = event["execution_arn"]
    execution_id = event["execution_id"]

    lock = ExecutionLock(
        os.environ["EXECUTION_LOCK_TABLE_NAME"],
    )

    if action == "acquire_lock":
        acquired = lock.acquire(execution_arn)

        return {
            "status": "SUCCESS" if acquired else "BUSY",
            "acquired": acquired,
        }

    if not lock.is_owner(execution_arn):
        raise RuntimeError("Execution does not own the pipeline lock")

    if action == "reconcile_ingestion":
        reconciler = IngestionReconciler(
            os.environ["PIPELINE_TABLE_NAME"],
        )

        deadline = datetime.fromisoformat(event["deadline"])

        if datetime.now(UTC) >= deadline:
            return {
                "status": "FAILED",
                "reason": "RECONCILIATION_TIMEOUT",
            }

        return reconciler.reconcile(event["run_id"])

    if action in {"record_progress", "finalize"}:
        manager = ManifestManager(
            bucket=os.environ["DATA_BUCKET"],
            execution_id=execution_id,
        )

        report = {
            "execution_id": execution_id,
            "execution_arn": execution_arn,
            "run_id": event["run_id"],
            "status": event["status"],
            "stage": event["stage"],
            "started_at": event["started_at"],
            "updated_at": datetime.now(UTC).isoformat(),
            "details": event.get("details", {}),
        }

        uri = manager.write("execution.json", report)

        return {
            "status": "SUCCESS",
            "manifest_uri": uri,
        }

    if action == "release_lock":
        if event.get("safe_to_release") is not True:
            raise RuntimeError("Lock release is not authorized")

        released = lock.release(execution_arn)

        return {
            "status": "SUCCESS" if released else "FAILED",
            "released": released,
        }

    raise ValueError(f"Unsupported orchestration action: {action}")