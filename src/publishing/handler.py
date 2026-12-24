"""AWS Lambda entry point for dashboard publication."""

import logging
import os
import re
import time

from src.processing.runtime.deadline import (
    CANCELLATION_BUFFER_SECONDS,
    DEADLINE_ENV_VAR,
)
from src.publishing.config import PublisherConfig
from src.publishing.publisher import DashboardPublisher
from src.publishing.validation import validate_snapshot

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    """Publish a dashboard for the supplied pipeline execution."""

    execution_id = event.get("execution_id")

    if not isinstance(execution_id, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,80}",
        execution_id,
    ):
        raise ValueError("Invalid execution ID")

    remaining = (
        context.get_remaining_time_in_millis() / 1000
    )

    budget = remaining - CANCELLATION_BUFFER_SECONDS

    if budget <= 0:
        raise TimeoutError("Insufficient publisher runtime")

    previous_deadline = os.environ.get(DEADLINE_ENV_VAR)

    os.environ[DEADLINE_ENV_VAR] = str(
        time.monotonic() + budget
    )

    try:
        publisher = DashboardPublisher(
            PublisherConfig.from_env()
        )

        if event.get("validate_only") is True:
            snapshot = publisher.build_snapshot(execution_id)
            payload = validate_snapshot(snapshot, require_public_policy=True)

            return {
                "status": "VALIDATED",
                "execution_id": execution_id,
                "snapshot_bytes": len(payload),
                "sections": list(snapshot["data"]),
                "coverage": snapshot["data"]["overview"]["coverage"],
                "queries_executed": snapshot["data"]["pipeline"][
                    "publisher_queries"
                ],
                "bytes_scanned": snapshot["data"]["pipeline"][
                    "publisher_bytes_scanned"
                ],
            }

        return publisher.publish(execution_id)

    finally:
        if previous_deadline is None:
            os.environ.pop(DEADLINE_ENV_VAR, None)
        else:
            os.environ[DEADLINE_ENV_VAR] = previous_deadline
