"""Retrieve, verify and persist AERIQ raw aviation payloads."""

import csv
import hashlib
import io
import json

import boto3
from botocore.exceptions import ClientError

from .settings import Settings


class PayloadValidationError(ValueError):
    """Raised when a staged payload fails validation."""


class PayloadConflictError(RuntimeError):
    """Raised when an existing Bronze object has conflicting data."""


class PayloadProcessor:
    """Process validated S3 claim check events."""

    def __init__(
        self,
        settings: Settings,
        s3_client=None,
    ):
        self.settings = settings

        self.s3 = s3_client or boto3.client(
            "s3",
            region_name=settings.region,
        )

    def read_payload(self, event: dict) -> bytes:
        """Retrieve a staged payload with bounded memory usage."""

        payload = event["payload"]

        response = self.s3.get_object(
            Bucket=payload["bucket"],
            Key=payload["key"],
        )

        stream = response["Body"]

        try:
            content_length = response["ContentLength"]

            if content_length > self.settings.max_payload_bytes:
                raise PayloadValidationError("Staged payload exceeds maximum size")

            if content_length != payload["size_bytes"]:
                raise PayloadValidationError("S3 content length mismatch")

            body = stream.read(payload["size_bytes"] + 1)

        finally:
            stream.close()

        if len(body) != payload["size_bytes"]:
            raise PayloadValidationError("Payload byte size mismatch")

        actual_checksum = hashlib.sha256(body).hexdigest()

        if actual_checksum != payload["sha256"]:
            raise PayloadValidationError("Payload checksum mismatch")

        return body

    @staticmethod
    def reject_json_constant(value):
        """Reject non-standard JSON numeric constants."""

        raise PayloadValidationError(f"Invalid JSON constant: {value}")

    def parse_json(self, body: bytes) -> dict:
        """Decode and validate a JSON payload."""

        try:
            parsed = json.loads(
                body.decode("utf-8"),
                parse_constant=self.reject_json_constant,
            )

        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise PayloadValidationError("Invalid JSON payload") from exc

        if not isinstance(parsed, dict):
            raise PayloadValidationError("JSON payload must be an object")

        return parsed

    @staticmethod
    def validate_airports(body: bytes) -> int:
        """Validate the OurAirports CSV structure."""

        required_columns = {
            "ident",
            "latitude_deg",
            "longitude_deg",
            "icao_code",
            "iata_code",
        }

        try:
            text = body.decode("utf-8-sig")

            reader = csv.DictReader(
                io.StringIO(text, newline=""),
                strict=True,
            )

            if not reader.fieldnames:
                raise PayloadValidationError("Airport CSV header is missing")

            if not required_columns.issubset(reader.fieldnames):
                raise PayloadValidationError("Airport CSV columns are missing")

            count = 0

            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise PayloadValidationError("Malformed airport CSV row")

                if not row["ident"].strip():
                    raise PayloadValidationError("Airport identifier is missing")

                count += 1

        except (UnicodeDecodeError, csv.Error) as exc:
            raise PayloadValidationError("Invalid airport CSV payload") from exc

        if count == 0:
            raise PayloadValidationError("Airport CSV contains no records")

        return count

    def validate_dataset(
        self,
        event: dict,
        body: bytes,
    ) -> tuple[dict | None, int]:
        """Validate dataset structure and count records."""

        dataset = event["dataset"]

        if dataset == "airports":
            return None, self.validate_airports(body)

        parsed = self.parse_json(body)

        if dataset == "aircraft_positions":
            records = parsed.get("ac")

            if not isinstance(records, list):
                raise PayloadValidationError("Aircraft observations are missing")

            if any(not isinstance(record, dict) for record in records):
                raise PayloadValidationError("Invalid aircraft observation")

            return parsed, len(records)

        if dataset == "aircraft_trajectories":
            records = parsed.get("trace")

            if not isinstance(records, list):
                raise PayloadValidationError("Aircraft trajectory is missing")

            if any(
                not isinstance(record, list) or len(record) < 4 for record in records
            ):
                raise PayloadValidationError("Invalid trajectory point")

            return parsed, len(records)

        if dataset == "network_statistics":
            if not isinstance(parsed.get("global"), dict):
                raise PayloadValidationError("Global network statistics are missing")

            return parsed, 1

        if dataset == "flight_routes":
            if not self.settings.airlabs_storage_allowed:
                raise PayloadValidationError("AirLabs storage is disabled")

            records = parsed.get("response")

            if not isinstance(records, list):
                raise PayloadValidationError("Flight route records are missing")

            if any(not isinstance(record, dict) for record in records):
                raise PayloadValidationError("Invalid flight route record")

            return parsed, len(records)

        raise PayloadValidationError("Unsupported dataset")

    def verify_existing_bronze(
        self,
        event: dict,
    ) -> None:
        """Verify that an existing Bronze object matches the event."""

        payload = event["payload"]

        response = self.s3.head_object(
            Bucket=payload["bucket"],
            Key=payload["bronze_key"],
        )

        metadata = response.get("Metadata", {})

        if (
            metadata.get("sha256") != payload["sha256"]
            or metadata.get("event-id") != event["event_id"]
            or metadata.get("run-id") != event["run_id"]
            or response["ContentLength"] != payload["size_bytes"]
        ):
            raise PayloadConflictError("Existing Bronze object conflicts with event")

    def persist_bronze(
        self,
        event: dict,
        body: bytes,
    ) -> bool:
        """Create a Bronze object without overwriting existing data."""

        payload = event["payload"]

        try:
            self.s3.put_object(
                Bucket=payload["bucket"],
                Key=payload["bronze_key"],
                Body=body,
                ContentType=payload["content_type"],
                ServerSideEncryption="AES256",
                IfNoneMatch="*",
                Metadata={
                    "event-id": event["event_id"],
                    "run-id": event["run_id"],
                    "dataset": event["dataset"],
                    "provider": event["provider"],
                    "sha256": payload["sha256"],
                    "ingested-at": event["ingested_at"],
                },
            )

            return True

        except ClientError as exc:
            error_code = exc.response["Error"]["Code"]

            if error_code not in {
                "PreconditionFailed",
                "412",
            }:
                raise

            self.verify_existing_bronze(event)

            return False

    def process(self, event: dict) -> dict:
        """Verify and persist an already validated event."""

        body = self.read_payload(event)

        parsed, actual_count = self.validate_dataset(
            event,
            body,
        )

        reported_count = event["record_count"]

        if event["dataset"] != "airports" and actual_count != reported_count:
            raise PayloadValidationError("Payload record count mismatch")

        created = self.persist_bronze(
            event,
            body,
        )

        return {
            "event_id": event["event_id"],
            "run_id": event["run_id"],
            "dataset": event["dataset"],
            "bronze_key": event["payload"]["bronze_key"],
            "record_count": actual_count,
            "reported_record_count": reported_count,
            "record_count_matches": (actual_count == reported_count),
            "payload_size_bytes": len(body),
            "sha256": event["payload"]["sha256"],
            "bronze_created": created,
            "parsed_payload": parsed,
        }
