"""AERIQ Lambda producer entry point."""

import json
import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import boto3
from botocore.exceptions import ClientError

from .api_client import (
    APIRequestError,
    AviationAPIClient,
    RateLimitError,
)
from .event_publisher import EventPublisher
from .quota_manager import QuotaExceededError, QuotaManager
from .regions import DEFAULT_RADIUS_NM, REGIONS
from .settings import load_settings

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def log_event(message: str, **fields) -> None:
    """Write structured application logs."""

    logger.info(
        json.dumps(
            {
                "message": message,
                "timestamp": datetime.now(UTC).isoformat(),
                **fields,
            }
        )
    )


def select_aircraft(
    aircraft: dict,
    observations: list,
) -> None:
    """Collect eligible aircraft and retain their freshest observation."""

    for observation in observations:
        if not isinstance(observation, dict):
            continue

        icao24 = str(observation.get("hex") or "").strip().lower()

        if len(icao24) != 6 or any(char not in "0123456789abcdef" for char in icao24):
            continue

        latitude = observation.get("lat")
        longitude = observation.get("lon")

        if not isinstance(latitude, (int, float)):
            continue

        if not isinstance(longitude, (int, float)):
            continue

        if not -90 <= latitude <= 90:
            continue

        if not -180 <= longitude <= 180:
            continue

        seen = observation.get("seen_pos")

        if not isinstance(seen, (int, float)):
            seen = 999999

        previous = aircraft.get(icao24)

        if previous is None or seen < previous:
            aircraft[icao24] = seen


def lambda_handler(event, context):
    """Execute one manually initiated aviation ingestion run."""

    if event is None:
        event = {}

    if not isinstance(event, dict):
        raise TypeError("Invocation event must be an object")

    settings = load_settings()

    run_id = str(UUID(event["run_id"])) if event.get("run_id") else str(uuid4())

    refresh_airports = event.get("refresh_airports", False)

    if not isinstance(refresh_airports, bool):
        raise TypeError("refresh_airports must be boolean")

    started_at = datetime.now(UTC)

    expires_at = int((started_at + timedelta(days=30)).timestamp())

    dynamodb = boto3.client(
        "dynamodb",
        region_name=settings.region,
    )

    quota_manager = QuotaManager(
        table_name=settings.quota_table,
        region=settings.region,
        dynamodb_client=dynamodb,
    )

    api = AviationAPIClient(
        settings=settings,
        quota_manager=quota_manager,
    )

    publisher = EventPublisher(settings)

    published = []
    failures = []
    skipped = []
    aircraft = {}

    # Prevent accidental reuse of an existing run identifier.
    try:
        dynamodb.put_item(
            TableName=settings.pipeline_table,
            Item={
                "run_id": {"S": run_id},
                "producer_status": {"S": "RUNNING"},
                "started_at": {"S": started_at.isoformat()},
                "expires_at": {"N": str(expires_at)},
            },
            ConditionExpression=("attribute_not_exists(run_id)"),
        )

    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise RuntimeError("Pipeline run identifier already exists") from None

        raise

    log_event(
        "producer_started",
        run_id=run_id,
    )

    def has_time_remaining() -> bool:
        """Reserve time for publishing and final state updates."""

        if context is None:
            return True

        return context.get_remaining_time_in_millis() > 120_000

    def publish_dataset(
        dataset,
        source_id,
        provider,
        payload,
        record_count,
    ):
        result = publisher.publish(
            run_id=run_id,
            dataset=dataset,
            source_id=source_id,
            provider=provider,
            payload=payload,
            record_count=record_count,
            ingested_at=started_at,
        )

        published.append(result)

        log_event(
            "dataset_published",
            run_id=run_id,
            dataset=dataset,
            source_id=source_id,
            event_id=result["event_id"],
            record_count=record_count,
            payload_size_bytes=result["payload_size_bytes"],
            event_size_bytes=result["event_size_bytes"],
        )

    def record_failure(dataset, source_id, exc):
        failure = {
            "dataset": dataset,
            "source_id": source_id,
            "error_type": type(exc).__name__,
        }

        failures.append(failure)

        log_event(
            "dataset_failed",
            run_id=run_id,
            **failure,
        )

    fatal_error = None

    try:
        # 1. Regional aircraft observations
        regional_requests = REGIONS[: settings.max_regional_requests]

        adsb_blocked = False

        for region in regional_requests:
            source_id = region["code"]

            if adsb_blocked or not has_time_remaining():
                skipped.append(
                    {
                        "dataset": "aircraft_positions",
                        "source_id": source_id,
                        "reason": "quota_rate_limit_or_deadline",
                    }
                )
                continue

            try:
                payload = api.fetch_region(
                    latitude=region["lat"],
                    longitude=region["lon"],
                    radius_nm=DEFAULT_RADIUS_NM,
                )

                observations = payload["ac"]

                publish_dataset(
                    dataset="aircraft_positions",
                    source_id=source_id,
                    provider="adsb",
                    payload=payload,
                    record_count=len(observations),
                )

                select_aircraft(
                    aircraft,
                    observations,
                )

            except (
                RateLimitError,
                QuotaExceededError,
            ) as exc:
                adsb_blocked = True

                record_failure(
                    "aircraft_positions",
                    source_id,
                    exc,
                )

            except APIRequestError as exc:
                record_failure(
                    "aircraft_positions",
                    source_id,
                    exc,
                )

        # 2. Aircraft trajectories
        # Prefer aircraft with the freshest known positions.
        selected_aircraft = sorted(
            aircraft,
            key=lambda icao24: (
                aircraft[icao24],
                icao24,
            ),
        )[: settings.max_trace_requests]

        for icao24 in selected_aircraft:
            if adsb_blocked or not has_time_remaining():
                skipped.append(
                    {
                        "dataset": "aircraft_trajectories",
                        "source_id": icao24,
                        "reason": "quota_rate_limit_or_deadline",
                    }
                )
                continue

            try:
                payload = api.fetch_trace(icao24)

                publish_dataset(
                    dataset="aircraft_trajectories",
                    source_id=icao24,
                    provider="adsb",
                    payload=payload,
                    record_count=len(payload["trace"]),
                )

            except (
                RateLimitError,
                QuotaExceededError,
            ) as exc:
                adsb_blocked = True

                record_failure(
                    "aircraft_trajectories",
                    icao24,
                    exc,
                )

            except APIRequestError as exc:
                record_failure(
                    "aircraft_trajectories",
                    icao24,
                    exc,
                )

        if len(selected_aircraft) < settings.max_trace_requests:
            skipped.append(
                {
                    "dataset": "aircraft_trajectories",
                    "reason": "insufficient_eligible_aircraft",
                }
            )

        # 3. Network statistics
        if has_time_remaining() and not adsb_blocked:
            try:
                payload = api.fetch_network_statistics()

                publish_dataset(
                    dataset="network_statistics",
                    source_id="global",
                    provider="adsb",
                    payload=payload,
                    record_count=1,
                )

            except APIRequestError as exc:
                record_failure(
                    "network_statistics",
                    "global",
                    exc,
                )
        else:
            skipped.append(
                {
                    "dataset": "network_statistics",
                    "reason": "provider_blocked_or_deadline",
                }
            )

        # 4. Airport reference data
        if refresh_airports:
            if has_time_remaining():
                try:
                    payload = api.fetch_airports()

                    publish_dataset(
                        dataset="airports",
                        source_id="global",
                        provider="ourairports",
                        payload=payload,
                        record_count=max(
                            len(payload.splitlines()) - 1,
                            0,
                        ),
                    )

                except APIRequestError as exc:
                    record_failure(
                        "airports",
                        "global",
                        exc,
                    )
            else:
                skipped.append(
                    {
                        "dataset": "airports",
                        "reason": "execution_deadline",
                    }
                )

        # 5. AirLabs flight route enrichment
        if settings.airlabs_storage_allowed:
            if has_time_remaining():
                try:
                    payload = api.fetch_airlabs_routes()

                    publish_dataset(
                        dataset="flight_routes",
                        source_id="global",
                        provider="airlabs",
                        payload=payload,
                        record_count=len(payload["response"]),
                    )

                except (
                    APIRequestError,
                    QuotaExceededError,
                ) as exc:
                    record_failure(
                        "flight_routes",
                        "global",
                        exc,
                    )
            else:
                skipped.append(
                    {
                        "dataset": "flight_routes",
                        "reason": "execution_deadline",
                    }
                )

    except Exception as exc:  # noqa: BLE001
        fatal_error = type(exc).__name__

        record_failure(
            "producer",
            "execution",
            exc,
        )

    finally:
        api.session.close()

    # 6. Final producer execution state
    completed_at = datetime.now(UTC)

    if fatal_error or not published:
        status = "FAILED"

    elif failures or skipped:
        status = "PARTIAL"

    else:
        status = "SUCCESS"

    total_records = sum(item["record_count"] for item in published)

    total_payload_bytes = sum(item["payload_size_bytes"] for item in published)

    total_event_bytes = sum(item["event_size_bytes"] for item in published)

    expected_event_ids = [item["event_id"] for item in published]

    duration_seconds = round(
        (completed_at - started_at).total_seconds(),
        3,
    )

    dynamodb.update_item(
        TableName=settings.pipeline_table,
        Key={
            "run_id": {"S": run_id},
        },
        UpdateExpression=(
            "SET producer_status = :status, "
            "producer_completed_at = :completed, "
            "expected_events = :expected, "
            "expected_event_ids = :event_ids, "
            "reported_records = :records, "
            "payload_bytes = :payload_bytes, "
            "event_bytes = :event_bytes, "
            "producer_failure_count = :failures, "
            "producer_skipped_count = :skipped, "
            "producer_duration_seconds = :duration"
        ),
        ExpressionAttributeValues={
            ":status": {"S": status},
            ":completed": {"S": completed_at.isoformat()},
            ":expected": {"N": str(len(published))},
            ":event_ids": {"L": [{"S": event_id} for event_id in expected_event_ids]},
            ":records": {"N": str(total_records)},
            ":payload_bytes": {"N": str(total_payload_bytes)},
            ":event_bytes": {"N": str(total_event_bytes)},
            ":failures": {"N": str(len(failures))},
            ":skipped": {"N": str(len(skipped))},
            ":duration": {"N": str(duration_seconds)},
        },
    )

    result = {
        "run_id": run_id,
        "producer_status": status,
        "started_at": started_at.isoformat(),
        "completed_at": completed_at.isoformat(),
        "duration_seconds": duration_seconds,
        "expected_events": len(published),
        "expected_event_ids": expected_event_ids,
        "reported_records": total_records,
        "unique_eligible_aircraft": len(aircraft),
        "payload_bytes": total_payload_bytes,
        "event_bytes": total_event_bytes,
        "failures": failures,
        "skipped": skipped,
        "reference_refresh_requested": refresh_airports,
        "airlabs_storage_allowed": (settings.airlabs_storage_allowed),
    }

    log_event(
        "producer_completed",
        **result,
    )

    if status == "FAILED":
        raise RuntimeError(f"Producer execution failed: {run_id}")

    return result
