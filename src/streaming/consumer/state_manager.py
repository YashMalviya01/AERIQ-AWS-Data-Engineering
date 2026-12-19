"""Manage AERIQ consumer operational state."""

import math
import re
from datetime import UTC, datetime
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError

from .settings import Settings


class StateManager:
    """Manage idempotent event and aircraft state updates."""

    def __init__(
        self,
        settings: Settings,
        dynamodb_client=None,
    ):
        self.settings = settings

        self.dynamodb = dynamodb_client or boto3.client(
            "dynamodb",
            region_name=settings.region,
        )

    @staticmethod
    def is_conditional_failure(exc: ClientError) -> bool:
        return exc.response["Error"]["Code"] == "ConditionalCheckFailedException"

    def get_run(self, run_id: str) -> dict:
        """Retrieve strongly consistent pipeline state."""

        response = self.dynamodb.get_item(
            TableName=self.settings.pipeline_table,
            Key={"run_id": {"S": run_id}},
            ConsistentRead=True,
        )

        item = response.get("Item")

        if not item:
            raise RuntimeError("Pipeline run does not exist")

        return item

    def is_event_processed(self, event: dict) -> bool:
        """Check whether an event has already completed."""

        item = self.get_run(event["run_id"])

        processed_ids = item.get(
            "processed_event_ids",
            {},
        ).get("SS", [])

        if event["event_id"] not in processed_ids:
            return False

        checksums = item.get(
            "processed_event_checksums",
            {},
        ).get("SS", [])

        identity = f"{event['event_id']}:{event['payload']['sha256']}"

        if identity not in checksums:
            raise RuntimeError("Processed event checksum conflict")

        return True

    @staticmethod
    def valid_number(value) -> bool:
        """Reject boolean and non-finite numeric values."""

        return type(value) in {int, float} and math.isfinite(value)

    def update_aircraft_state(
        self,
        event: dict,
        payload: dict,
    ) -> dict:
        """Update latest aircraft positions without state regression."""

        ingested_at = datetime.fromisoformat(event["ingested_at"]).astimezone(UTC)

        snapshot_timestamp = payload.get("now")

        if (
            not self.valid_number(snapshot_timestamp)
            or snapshot_timestamp <= 0
            or snapshot_timestamp > ingested_at.timestamp() + 300
        ):
            snapshot_timestamp = ingested_at.timestamp()

        now = datetime.now(UTC)

        expires_at = int(now.timestamp()) + self.settings.aircraft_state_ttl_seconds

        updated = 0
        stale = 0
        skipped = 0

        for aircraft in payload.get("ac", []):
            if not isinstance(aircraft, dict):
                skipped += 1
                continue

            icao24 = aircraft.get("hex")

            if not isinstance(icao24, str):
                skipped += 1
                continue

            icao24 = icao24.strip().lower()

            if not re.fullmatch(r"[a-f0-9]{6}", icao24):
                skipped += 1
                continue

            latitude = aircraft.get("lat")
            longitude = aircraft.get("lon")

            if (
                not self.valid_number(latitude)
                or not self.valid_number(longitude)
                or not -90 <= latitude <= 90
                or not -180 <= longitude <= 180
            ):
                skipped += 1
                continue

            seen_pos = aircraft.get("seen_pos")

            if (
                not self.valid_number(seen_pos)
                or seen_pos < 0
                or seen_pos > snapshot_timestamp
            ):
                skipped += 1
                continue

            observed_at = Decimal(str(snapshot_timestamp - seen_pos))

            if observed_at < Decimal(
                str(now.timestamp() - self.settings.aircraft_state_ttl_seconds)
            ):
                stale += 1
                continue

            item = {
                "icao24": {"S": icao24},
                "latitude": {"N": str(latitude)},
                "longitude": {"N": str(longitude)},
                "observed_at": {"N": str(observed_at)},
                "ingested_at": {"S": event["ingested_at"]},
                "updated_at": {"S": now.isoformat()},
                "expires_at": {"N": str(expires_at)},
                "source_id": {"S": event["source_id"]},
                "run_id": {"S": event["run_id"]},
                "event_id": {"S": event["event_id"]},
            }

            callsign = aircraft.get("flight")

            if isinstance(callsign, str) and callsign.strip():
                item["callsign"] = {"S": callsign.strip()}

            registration = aircraft.get("r")

            if isinstance(registration, str) and registration.strip():
                item["registration"] = {"S": registration.strip()}

            aircraft_type = aircraft.get("t")

            if isinstance(aircraft_type, str) and aircraft_type.strip():
                item["aircraft_type"] = {"S": aircraft_type.strip()}

            numeric_fields = {
                "alt_baro": "altitude_ft",
                "alt_geom": "geometric_altitude_ft",
                "gs": "ground_speed_knots",
                "track": "track_degrees",
                "baro_rate": "vertical_rate_fpm",
            }

            for source, destination in numeric_fields.items():
                value = aircraft.get(source)

                if self.valid_number(value):
                    item[destination] = {"N": str(value)}

            if aircraft.get("alt_baro") == "ground":
                item["on_ground"] = {"BOOL": True}

            elif self.valid_number(aircraft.get("alt_baro")):
                item["on_ground"] = {"BOOL": False}

            try:
                self.dynamodb.put_item(
                    TableName=self.settings.aircraft_state_table,
                    Item=item,
                    ConditionExpression=(
                        "attribute_not_exists(icao24) OR observed_at < :observed"
                    ),
                    ExpressionAttributeValues={":observed": {"N": str(observed_at)}},
                )

                updated += 1

            except ClientError as exc:
                if not self.is_conditional_failure(exc):
                    raise

                stale += 1

        return {
            "updated": updated,
            "stale": stale,
            "skipped": skipped,
        }

    def mark_event_processed(
        self,
        event: dict,
        result: dict,
    ) -> bool:
        """Atomically register an event and its processing metrics."""

        event_id = event["event_id"]

        identity = f"{event_id}:{event['payload']['sha256']}"

        now = datetime.now(UTC).isoformat()

        try:
            self.dynamodb.update_item(
                TableName=self.settings.pipeline_table,
                Key={"run_id": {"S": event["run_id"]}},
                UpdateExpression=(
                    "SET consumer_updated_at = :now "
                    "ADD processed_event_ids :ids, "
                    "processed_event_checksums :checksums, "
                    "processed_events :one, "
                    "processed_records :records, "
                    "processed_payload_bytes :bytes"
                ),
                ConditionExpression=(
                    "attribute_exists(run_id) AND "
                    "(attribute_not_exists(processed_event_ids) "
                    "OR NOT contains(processed_event_ids, :event_id))"
                ),
                ExpressionAttributeValues={
                    ":now": {"S": now},
                    ":ids": {"SS": [event_id]},
                    ":checksums": {"SS": [identity]},
                    ":event_id": {"S": event_id},
                    ":one": {"N": "1"},
                    ":records": {"N": str(result["record_count"])},
                    ":bytes": {"N": str(result["payload_size_bytes"])},
                },
            )

            return True

        except ClientError as exc:
            if not self.is_conditional_failure(exc):
                raise

            if not self.is_event_processed(event):
                raise

            return False

    def reconcile_run(self, run_id: str) -> str:
        """Compare expected and processed event identities."""

        item = self.get_run(run_id)

        producer_status = item.get(
            "producer_status",
            {},
        ).get("S", "RUNNING")

        if producer_status == "RUNNING":
            return "PROCESSING"

        if producer_status not in {
            "SUCCESS",
            "PARTIAL",
            "FAILED",
        }:
            raise RuntimeError("Invalid producer status")

        expected_ids = {
            value["S"]
            for value in item.get(
                "expected_event_ids",
                {},
            ).get("L", [])
        }

        processed_ids = set(
            item.get(
                "processed_event_ids",
                {},
            ).get("SS", [])
        )

        expected_count = int(
            item.get(
                "expected_events",
                {},
            ).get("N", "0")
        )

        if producer_status == "FAILED":
            return "FAILED"

        if len(expected_ids) != expected_count:
            raise RuntimeError("Expected event count is inconsistent")

        if not expected_ids or expected_ids != processed_ids:
            return "PROCESSING"

        status = "SUCCESS" if producer_status == "SUCCESS" else "PARTIAL"

        now = datetime.now(UTC).isoformat()

        self.dynamodb.update_item(
            TableName=self.settings.pipeline_table,
            Key={"run_id": {"S": run_id}},
            UpdateExpression=(
                "SET consumer_status = :status, "
                "consumer_completed_at = "
                "if_not_exists(consumer_completed_at, :now)"
            ),
            ConditionExpression=(
                "producer_status = :producer_status "
                "AND processed_event_ids = :processed "
                "AND expected_event_ids = :expected"
            ),
            ExpressionAttributeValues={
                ":status": {"S": status},
                ":now": {"S": now},
                ":producer_status": {"S": producer_status},
                ":processed": {"SS": sorted(processed_ids)},
                ":expected": item["expected_event_ids"],
            },
        )

        return status
