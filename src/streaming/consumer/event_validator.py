"""Validate AERIQ claim check events before processing."""

import json
import re
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

from .settings import Settings


class EventValidationError(ValueError):
    """Raised when an incoming event violates the event contract."""


SCHEMA_VERSION = "1.0.0"
EVENT_TYPE = "aviation.raw.ingested"

DATASET_PROVIDERS = {
    "aircraft_positions": "adsb",
    "aircraft_trajectories": "adsb",
    "network_statistics": "adsb",
    "airports": "ourairports",
    "flight_routes": "airlabs",
}

REQUIRED_EVENT_FIELDS = frozenset(
    {
        "schema_version",
        "event_id",
        "event_type",
        "run_id",
        "dataset",
        "provider",
        "source_id",
        "ingested_at",
        "ingestion_date",
        "record_count",
        "payload",
    }
)

REQUIRED_PAYLOAD_FIELDS = frozenset(
    {
        "bucket",
        "key",
        "bronze_key",
        "content_type",
        "size_bytes",
        "sha256",
    }
)


def validate_uuid(value, field_name: str) -> str:
    """Validate a canonical UUID string."""

    if not isinstance(value, str):
        raise EventValidationError(f"Invalid {field_name}")

    try:
        normalized = str(UUID(value))
    except ValueError as exc:
        raise EventValidationError(f"Invalid {field_name}") from exc

    if normalized != value:
        raise EventValidationError(f"Non-canonical {field_name}")

    return normalized


def validate_timestamp(value) -> datetime:
    """Validate and normalize a timezone-aware timestamp."""

    if not isinstance(value, str):
        raise EventValidationError("Invalid ingested_at")

    try:
        timestamp = datetime.fromisoformat(value)
    except ValueError as exc:
        raise EventValidationError("Invalid ingested_at") from exc

    if timestamp.utcoffset() is None:
        raise EventValidationError("Timestamp must include timezone")

    return timestamp.astimezone(UTC)


def validate_event(
    message_body: str,
    settings: Settings,
) -> dict:
    """Validate an SQS message against the AERIQ event contract."""

    if not isinstance(message_body, str):
        raise EventValidationError("Message body must be a string")

    try:
        event = json.loads(message_body)
    except json.JSONDecodeError as exc:
        raise EventValidationError("Invalid event JSON") from exc

    if not isinstance(event, dict):
        raise EventValidationError("Event must be a JSON object")

    if not REQUIRED_EVENT_FIELDS.issubset(event):
        raise EventValidationError("Missing required event fields")

    if event["schema_version"] != SCHEMA_VERSION:
        raise EventValidationError("Unsupported schema version")

    if event["event_type"] != EVENT_TYPE:
        raise EventValidationError("Unsupported event type")

    event_id = validate_uuid(
        event["event_id"],
        "event_id",
    )

    run_id = validate_uuid(
        event["run_id"],
        "run_id",
    )

    dataset = event["dataset"]
    provider = event["provider"]
    source_id = event["source_id"]

    if not isinstance(dataset, str) or dataset not in DATASET_PROVIDERS:
        raise EventValidationError("Unsupported dataset")

    if provider != DATASET_PROVIDERS[dataset]:
        raise EventValidationError("Dataset and provider mismatch")

    if provider == "airlabs" and not settings.airlabs_storage_allowed:
        raise EventValidationError("AirLabs storage is disabled")

    if not isinstance(source_id, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,100}",
        source_id,
    ):
        raise EventValidationError("Invalid source_id")

    expected_event_id = str(
        uuid5(
            NAMESPACE_URL,
            f"aeriq:{run_id}:{dataset}:{source_id}",
        )
    )

    if event_id != expected_event_id:
        raise EventValidationError("Event identifier mismatch")

    timestamp = validate_timestamp(event["ingested_at"])

    ingestion_date = timestamp.date().isoformat()

    if event["ingestion_date"] != ingestion_date:
        raise EventValidationError("Ingestion date mismatch")

    record_count = event["record_count"]

    if type(record_count) is not int or record_count < 0:
        raise EventValidationError("Invalid record count")

    payload = event["payload"]

    if not isinstance(payload, dict):
        raise EventValidationError("Invalid payload metadata")

    if not REQUIRED_PAYLOAD_FIELDS.issubset(payload):
        raise EventValidationError("Missing required payload fields")

    if payload["bucket"] != settings.data_bucket:
        raise EventValidationError("Unauthorized payload bucket")

    size_bytes = payload["size_bytes"]

    if (
        type(size_bytes) is not int
        or size_bytes <= 0
        or size_bytes > settings.max_payload_bytes
    ):
        raise EventValidationError("Invalid payload size")

    checksum = payload["sha256"]

    if not isinstance(checksum, str) or not re.fullmatch(
        r"[a-f0-9]{64}",
        checksum,
    ):
        raise EventValidationError("Invalid SHA-256 checksum")

    if dataset == "airports":
        expected_content_type = "text/csv"
        extension = "csv"
    else:
        expected_content_type = "application/json"
        extension = "json"

    if payload["content_type"] != expected_content_type:
        raise EventValidationError("Invalid payload content type")

    expected_staging_key = (
        f"staging/ingestion/dataset={dataset}/"
        f"ingestion_date={ingestion_date}/"
        f"run_id={run_id}/"
        f"{event_id}-{checksum}.{extension}"
    )

    expected_bronze_key = (
        f"bronze/{dataset}/"
        f"ingestion_date={ingestion_date}/"
        f"run_id={run_id}/"
        f"{event_id}.{extension}"
    )

    if payload["key"] != expected_staging_key:
        raise EventValidationError("Unauthorized staging object path")

    if payload["bronze_key"] != expected_bronze_key:
        raise EventValidationError("Unauthorized Bronze object path")

    return event
