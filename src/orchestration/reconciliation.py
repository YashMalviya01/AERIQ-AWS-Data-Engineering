"""Reconcile producer and consumer ingestion state."""

from decimal import Decimal

import boto3


class IngestionReconciler:

    TERMINAL_PRODUCER_STATES = frozenset({
        "SUCCESS",
        "PARTIAL",
        "FAILED",
    })

    def __init__(
        self,
        table_name: str,
        dynamodb_resource=None,
    ):

        resource = (
            dynamodb_resource
            if dynamodb_resource is not None
            else boto3.resource("dynamodb")
        )

        self.table = resource.Table(table_name)

    def get_run(self, run_id: str) -> dict | None:
        """Retrieve the latest consistent ingestion state."""

        if not isinstance(run_id, str) or not run_id.strip():
            raise ValueError("A valid run_id is required.")

        response = self.table.get_item(
            Key={"run_id": run_id},
            ConsistentRead=True,
        )

        return response.get("Item")

    @staticmethod
    def read_count(item, name, default=None):
        """Validate DynamoDB numeric counters."""

        value = item.get(name, default)

        if isinstance(value, bool) or not isinstance(
            value,
            (int, Decimal),
        ):
            raise TypeError(f"Invalid counter: {name}")

        if isinstance(value, Decimal) and not value.is_finite():
            raise ValueError(f"Invalid counter: {name}")

        if value < 0 or value != int(value):
            raise ValueError(f"Invalid counter: {name}")

        return int(value)

    @staticmethod
    def read_event_ids(item, name, default=None):
        """Normalize event ID collections."""

        values = item.get(name, default)

        if not isinstance(values, (list, set, tuple)):
            raise TypeError(f"Invalid event IDs: {name}")

        if any(
            not isinstance(value, str) or not value.strip()
            for value in values
        ):
            raise ValueError(f"Invalid event IDs: {name}")

        unique_values = set(values)

        if len(unique_values) != len(values):
            raise ValueError(f"Duplicate event IDs: {name}")

        return unique_values

    @staticmethod
    def result(
        run_id,
        status,
        reason,
        **metrics,
    ):
        """Build a JSON-compatible orchestration response."""

        return {
            "run_id": run_id,
            "status": status,
            "reason": reason,
            **metrics,
        }

    def reconcile(self, run_id: str) -> dict:
        """Compare producer expectations with consumer state."""

        item = self.get_run(run_id)

        if item is None:
            return self.result(
                run_id,
                "PENDING",
                "RUN_NOT_FOUND",
            )

        producer_status = item.get("producer_status")

        if producer_status == "FAILED":
            return self.result(
                run_id,
                "FAILED",
                "PRODUCER_FAILED",
                producer_status=producer_status,
            )

        if producer_status not in self.TERMINAL_PRODUCER_STATES:
            return self.result(
                run_id,
                "PENDING",
                "PRODUCER_NOT_COMPLETE",
                producer_status=producer_status,
            )

        try:

            expected_events = self.read_count(
                item,
                "expected_events",
            )

            processed_events = self.read_count(
                item,
                "processed_events",
                0,
            )

            expected_ids = self.read_event_ids(
                item,
                "expected_event_ids",
            )

            processed_ids = self.read_event_ids(
                item,
                "processed_event_ids",
                [],
            )

            expected_records = self.read_count(
                item,
                "reported_records",
            )

            processed_records = self.read_count(
                item,
                "processed_records",
                0,
            )

            expected_bytes = self.read_count(
                item,
                "payload_bytes",
            )

            processed_bytes = self.read_count(
                item,
                "processed_payload_bytes",
                0,
            )

        except (TypeError, ValueError) as exc:

            return self.result(
                run_id,
                "FAILED",
                "INVALID_INGESTION_STATE",
                error=str(exc),
            )

        missing_ids = expected_ids - processed_ids

        unexpected_ids = processed_ids - expected_ids

        metrics = {
            "producer_status": producer_status,
            "consumer_status": item.get("consumer_status"),
            "partial_ingestion": producer_status == "PARTIAL",
            "expected_events": expected_events,
            "processed_events": processed_events,
            "missing_events": len(missing_ids),
            "unexpected_events": len(unexpected_ids),
            "missing_event_ids": sorted(missing_ids),
            "unexpected_event_ids": sorted(unexpected_ids),
            "expected_records": expected_records,
            "processed_records": processed_records,
            "expected_payload_bytes": expected_bytes,
            "processed_payload_bytes": processed_bytes,
        }

        if expected_events == 0:

            return self.result(
                run_id,
                "FAILED",
                "NO_EXPECTED_EVENTS",
                **metrics,
            )

        if expected_events != len(expected_ids):

            return self.result(
                run_id,
                "FAILED",
                "PRODUCER_EVENT_COUNT_MISMATCH",
                **metrics,
            )

        if processed_events != len(processed_ids):

            return self.result(
                run_id,
                "FAILED",
                "CONSUMER_EVENT_COUNT_MISMATCH",
                **metrics,
            )

        if unexpected_ids:

            return self.result(
                run_id,
                "FAILED",
                "UNEXPECTED_EVENTS",
                **metrics,
            )

        if (
            processed_records > expected_records
            or processed_bytes > expected_bytes
        ):

            return self.result(
                run_id,
                "FAILED",
                "CONSUMER_TOTALS_EXCEEDED",
                **metrics,
            )

        if missing_ids:

            return self.result(
                run_id,
                "PENDING",
                "WAITING_FOR_CONSUMER",
                **metrics,
            )

        if processed_records != expected_records:

            return self.result(
                run_id,
                "FAILED",
                "RECORD_COUNT_MISMATCH",
                **metrics,
            )

        if processed_bytes != expected_bytes:

            return self.result(
                run_id,
                "FAILED",
                "PAYLOAD_BYTES_MISMATCH",
                **metrics,
            )

        return self.result(
            run_id,
            "SUCCESS",
            "ALL_EVENTS_RECONCILED",
            **metrics,
        )