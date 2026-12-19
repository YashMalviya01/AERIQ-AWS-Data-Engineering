"""AERIQ SQS consumer Lambda entry point."""

import json
import logging

from .event_validator import validate_event
from .payload_processor import PayloadProcessor
from .settings import load_settings
from .state_manager import StateManager

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def log_event(message: str, **fields) -> None:
    """Write structured CloudWatch logs."""

    logger.info(
        json.dumps(
            {
                "message": message,
                **fields,
            },
            default=str,
        )
    )


def lambda_handler(event, context):
    """Process SQS records using partial batch responses."""

    if not isinstance(event, dict):
        raise TypeError("Invocation must be an object")

    records = event.get("Records")

    if not isinstance(records, list):
        raise TypeError("Missing or invalid SQS records")

    settings = load_settings()

    processor = PayloadProcessor(settings)
    state = StateManager(settings)

    failures = []

    for record in records:
        message_id = record["messageId"]

        if context is not None and context.get_remaining_time_in_millis() < 15000:
            failures.append({"itemIdentifier": message_id})

            log_event(
                "consumer_deadline_reached",
                message_id=message_id,
            )

            continue

        validated = None

        try:
            if record.get("eventSource") != "aws:sqs":
                raise ValueError("Unsupported event source")

            validated = validate_event(
                record["body"],
                settings,
            )

            if state.is_event_processed(validated):
                status = state.reconcile_run(validated["run_id"])

                log_event(
                    "duplicate_event_skipped",
                    message_id=message_id,
                    event_id=validated["event_id"],
                    run_id=validated["run_id"],
                    consumer_status=status,
                )

                continue

            result = processor.process(validated)

            aircraft_metrics = {
                "updated": 0,
                "stale": 0,
                "skipped": 0,
            }

            if validated["dataset"] == "aircraft_positions":
                aircraft_metrics = state.update_aircraft_state(
                    validated,
                    result["parsed_payload"],
                )

            newly_processed = state.mark_event_processed(
                validated,
                result,
            )

            status = state.reconcile_run(validated["run_id"])

            log_event(
                "consumer_event_processed",
                message_id=message_id,
                event_id=validated["event_id"],
                run_id=validated["run_id"],
                dataset=validated["dataset"],
                record_count=result["record_count"],
                reported_record_count=(result["reported_record_count"]),
                record_count_matches=(result["record_count_matches"]),
                payload_size_bytes=(result["payload_size_bytes"]),
                bronze_created=result["bronze_created"],
                newly_processed=newly_processed,
                aircraft_updated=aircraft_metrics["updated"],
                aircraft_stale=aircraft_metrics["stale"],
                aircraft_skipped=aircraft_metrics["skipped"],
                consumer_status=status,
            )

        except Exception as exc:  # noqa: BLE001
            failures.append({"itemIdentifier": message_id})

            log_event(
                "consumer_event_failed",
                message_id=message_id,
                event_id=(validated["event_id"] if validated else None),
                run_id=(validated["run_id"] if validated else None),
                error_type=type(exc).__name__,
            )

    log_event(
        "consumer_batch_completed",
        received_messages=len(records),
        successful_messages=len(records) - len(failures),
        failed_messages=len(failures),
    )

    return {
        "batchItemFailures": failures,
    }
