"""Shared execution deadline management."""

import math
import os
import time

DEADLINE_ENV_VAR = "AERIQ_QUERY_DEADLINE"

CANCELLATION_BUFFER_SECONDS = 30


def get_execution_deadline() -> float | None:
    """Read the optional monotonic execution deadline."""

    value = os.getenv(DEADLINE_ENV_VAR)

    if value is None:
        return None

    deadline = float(value)

    if not math.isfinite(deadline):
        raise ValueError("Invalid execution deadline.")

    return deadline


def get_query_deadline(timeout: float) -> float:
    """Return the earliest query or execution deadline."""

    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Query timeout must be positive.")

    query_deadline = time.monotonic() + timeout

    execution_deadline = get_execution_deadline()

    if execution_deadline is not None:
        return min(
            query_deadline,
            execution_deadline,
        )

    return query_deadline


def remaining_seconds(deadline: float) -> float:
    """Return the remaining execution budget."""

    return max(
        0.0,
        deadline - time.monotonic(),
    )


def ensure_time_available(deadline: float) -> None:
    """Prevent operations after the execution deadline."""

    if remaining_seconds(deadline) <= 0:
        raise TimeoutError(
            "Athena execution deadline exceeded."
        )