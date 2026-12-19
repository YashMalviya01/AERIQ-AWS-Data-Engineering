"""Publish aviation events using the S3 claim check pattern."""

import hashlib
import json
import re
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

import boto3

from .settings import Settings


class EventPublisher:
    """Stage raw payloads in S3 and publish references to Kinesis."""

    SCHEMA_VERSION = "1.0.0"

    ALLOWED_DATASETS = frozenset(
        {
            "aircraft_positions",
            "aircraft_trajectories",
            "airports",
            "network_statistics",
            "flight_routes",
        }
    )

    def __init__(
        self,
        settings: Settings,
        s3_client=None,
        kinesis_client=None,
    ):
        self.settings = settings

        self.s3 = s3_client or boto3.client(
            "s3",
            region_name=settings.region,
        )

        self.kinesis = kinesis_client or boto3.client(
            "kinesis",
            region_name=settings.region,
        )

    @staticmethod
    def serialize_payload(
        payload: dict | list | str,
    ) -> tuple[bytes, str, str]:
        """Serialize JSON or CSV without losing raw data fields."""

        if isinstance(payload, str):
            return (
                payload.encode("utf-8"),
                "text/csv",
                "csv",
            )

        if not isinstance(payload, (dict, list)):
            raise TypeError("Unsupported payload type")

        body = json.dumps(
            payload,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")

        return body, "application/json", "json"

    @staticmethod
    def generate_event_id(
        run_id: str,
        dataset: str,
        source_id: str,
    ) -> str:
        """Generate a deterministic event identifier."""

        identity = f"aeriq:{run_id}:{dataset}:{source_id}"

        return str(uuid5(NAMESPACE_URL, identity))

    def publish(
        self,
        run_id: str,
        dataset: str,
        source_id: str,
        provider: str,
        payload: dict | list | str,
        record_count: int,
        ingested_at: datetime | None = None,
    ) -> dict:
        """Stage a payload and publish its event envelope."""

        run_id = str(UUID(run_id))

        if dataset not in self.ALLOWED_DATASETS:
            raise ValueError("Unsupported dataset")

        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", source_id):
            raise ValueError("Invalid source identifier")

        if provider not in {"adsb", "airlabs", "ourairports"}:
            raise ValueError("Unsupported provider")

        if provider == "airlabs" and not (self.settings.airlabs_storage_allowed):
            raise PermissionError("AirLabs storage is disabled")

        if record_count < 0:
            raise ValueError("Record count cannot be negative")

        ingested_at = ingested_at or datetime.now(UTC)

        if ingested_at.tzinfo is None:
            raise ValueError("Timestamp must be timezone-aware")

        ingested_at = ingested_at.astimezone(UTC)

        event_id = self.generate_event_id(
            run_id=run_id,
            dataset=dataset,
            source_id=source_id,
        )

        body, content_type, extension = self.serialize_payload(payload)

        checksum = hashlib.sha256(body).hexdigest()

        ingestion_date = ingested_at.strftime("%Y-%m-%d")

        staging_key = (
            f"staging/ingestion/"
            f"dataset={dataset}/"
            f"ingestion_date={ingestion_date}/"
            f"run_id={run_id}/"
            f"{event_id}-{checksum}.{extension}"
        )

        bronze_key = (
            f"bronze/{dataset}/"
            f"ingestion_date={ingestion_date}/"
            f"run_id={run_id}/"
            f"{event_id}.{extension}"
        )

        self.s3.put_object(
            Bucket=self.settings.data_bucket,
            Key=staging_key,
            Body=body,
            ContentType=content_type,
            ServerSideEncryption="AES256",
            Metadata={
                "event-id": event_id,
                "run-id": run_id,
                "dataset": dataset,
                "provider": provider,
                "sha256": checksum,
            },
        )

        event = {
            "schema_version": self.SCHEMA_VERSION,
            "event_id": event_id,
            "event_type": "aviation.raw.ingested",
            "run_id": run_id,
            "dataset": dataset,
            "provider": provider,
            "source_id": source_id,
            "ingested_at": ingested_at.isoformat(),
            "ingestion_date": ingestion_date,
            "record_count": record_count,
            "payload": {
                "bucket": self.settings.data_bucket,
                "key": staging_key,
                "bronze_key": bronze_key,
                "content_type": content_type,
                "size_bytes": len(body),
                "sha256": checksum,
            },
        }

        event_body = json.dumps(
            event,
            separators=(",", ":"),
        ).encode("utf-8")

        response = self.kinesis.put_record(
            StreamName=self.settings.stream_name,
            Data=event_body,
            PartitionKey=event_id,
        )

        return {
            "event_id": event_id,
            "dataset": dataset,
            "source_id": source_id,
            "record_count": record_count,
            "payload_size_bytes": len(body),
            "event_size_bytes": len(event_body),
            "staging_key": staging_key,
            "bronze_key": bronze_key,
            "shard_id": response["ShardId"],
            "sequence_number": response["SequenceNumber"],
        }
