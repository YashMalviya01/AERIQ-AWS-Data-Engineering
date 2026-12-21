"""Dashboard snapshot validation."""

import json
import re
from datetime import datetime

from src.publishing.config import MAX_SNAPSHOT_BYTES, SCHEMA_VERSION

REQUIRED_SECTIONS = frozenset({
    "overview",
    "radar",
    "aircraft",
    "traffic",
    "regions",
    "operations",
    "pipeline",
    "documentation",
})


def validate_snapshot(snapshot: dict) -> bytes:
    """Validate and serialize a dashboard snapshot."""

    if snapshot.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Invalid dashboard schema version")

    if not re.fullmatch(
        r"[A-Za-z0-9_-]{1,80}",
        snapshot.get("execution_id", ""),
    ):
        raise ValueError("Invalid execution ID")

    generated_at = datetime.fromisoformat(
        snapshot["generated_at"]
    )

    if generated_at.tzinfo is None:
        raise ValueError("Timestamp must include timezone")

    data = snapshot.get("data")

    if not isinstance(data, dict):
        raise TypeError("Invalid dashboard data")

    if not REQUIRED_SECTIONS.issubset(data):
        raise ValueError("Missing dashboard sections")

    if any(
        not isinstance(data[name], dict)
        for name in REQUIRED_SECTIONS
    ):
        raise ValueError("Invalid dashboard section")

    overview = data["overview"]["metrics"]

    counts = [
        overview["airborne"],
        overview["grounded"],
        overview["unknown_status"],
    ]

    total = overview["aircraft_observed"]

    if any(
        type(value) is not int or value < 0
        for value in [total, *counts]
    ):
        raise ValueError("Invalid aircraft counts")

    if total <= 0 or sum(counts) != total:
        raise ValueError("Aircraft status reconciliation failed")

    radar = data["radar"]
    positions = radar["positions"]

    if not positions:
        raise ValueError("No aircraft positions available")

    identifiers = set()

    for position in positions:
        identifier = position["icao24"]

        if not identifier or identifier in identifiers:
            raise ValueError("Duplicate or missing aircraft ID")

        identifiers.add(identifier)

    if len(positions) > total:
        raise ValueError("Invalid aircraft position coverage")

    for dataset in (
        positions,
        radar["trajectories"],
        radar["airports"],
    ):
        for row in dataset:
            if not (
                -90 <= row["latitude"] <= 90
                and -180 <= row["longitude"] <= 180
            ):
                raise ValueError("Invalid geographic coordinates")

    for route in radar["routes"]:
        for endpoint in ("departure", "arrival"):
            if not (
                -90 <= route[f"{endpoint}_latitude"] <= 90
                and -180 <= route[f"{endpoint}_longitude"] <= 180
            ):
                raise ValueError("Invalid route coordinates")

    payload = json.dumps(
        snapshot,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

    if len(payload) > MAX_SNAPSHOT_BYTES:
        raise ValueError(
            f"Dashboard exceeds size limit: {len(payload)} bytes"
        )

    return payload
