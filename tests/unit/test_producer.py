"""Unit tests for AERIQ API client and producer orchestration."""

from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
import requests

from src.ingestion.producer.api_client import (
    APIRequestError,
    AviationAPIClient,
    RateLimitError,
)
from src.ingestion.producer.handler import (
    lambda_handler,
    select_aircraft,
)
from src.ingestion.producer.quota_manager import QuotaExceededError
from src.ingestion.producer.settings import Settings

MODULE = "src.ingestion.producer"


@pytest.fixture
def settings():
    return Settings(
        environment="dev",
        region="ap-southeast-2",
        data_bucket="aeriq-test-data-lake",
        queue_url=(
            "https://sqs.ap-southeast-2.amazonaws.com/123456789012/aeriq-test-queue"
        ),
        quota_table="aeriq-test-quotas",
        pipeline_table="aeriq-test-runs",
        adsb_daily_limit=500,
        airlabs_monthly_limit=1000,
        max_regional_requests=1,
        max_trace_requests=1,
        request_interval_seconds=5,
        airlabs_storage_allowed=False,
    )


@pytest.fixture
def quota():
    return MagicMock()


@pytest.fixture
def session():
    return MagicMock()


@pytest.fixture
def api(settings, quota, session):
    return AviationAPIClient(
        settings=settings,
        quota_manager=quota,
        session=session,
    )


@pytest.fixture
def observations():
    return [
        {
            "hex": "407131",
            "lat": 51.78,
            "lon": -6.56,
            "seen_pos": 0.1,
        }
    ]


def mock_response(session, payload, status=200):
    response = MagicMock()
    response.status_code = status
    response.json.return_value = payload

    session.get.return_value = response

    return response


# ============================================================
# API CLIENT TESTS
# ============================================================


def test_fetch_region(api, session, quota, observations):
    mock_response(session, {"ac": observations})

    result = api.fetch_region(51.47, -0.45)

    assert result["ac"] == observations

    quota.reserve_request.assert_called_once_with(
        provider="adsb",
        limit=500,
    )


def test_fetch_trace(api, session):
    payload = {
        "icao": "407131",
        "trace": [[0, 51.78, -6.56, 39000]],
    }

    mock_response(session, payload)

    result = api.fetch_trace("407131")

    assert result == payload


def test_invalid_aircraft_identifier(api, session):
    with pytest.raises(ValueError, match="ICAO24"):
        api.fetch_trace("invalid")

    session.get.assert_not_called()


def test_invalid_latitude(api, session):
    with pytest.raises(ValueError, match="latitude"):
        api.fetch_region(100, 0)

    session.get.assert_not_called()


def test_invalid_longitude(api, session):
    with pytest.raises(ValueError, match="longitude"):
        api.fetch_region(0, 200)

    session.get.assert_not_called()


def test_invalid_radius(api, session):
    with pytest.raises(ValueError, match="radius"):
        api.fetch_region(51.47, -0.45, 500)

    session.get.assert_not_called()


def test_quota_exhaustion_blocks_request(api, session, quota):
    quota.reserve_request.side_effect = QuotaExceededError("Quota exhausted")

    with pytest.raises(QuotaExceededError):
        api.fetch_region(51.47, -0.45)

    session.get.assert_not_called()


def test_http_429_blocks_provider(api, session, quota):
    mock_response(session, {}, status=429)

    with pytest.raises(RateLimitError):
        api.fetch_region(51.47, -0.45)

    with pytest.raises(RateLimitError):
        api.fetch_region(40.64, -73.78)

    session.get.assert_called_once()
    quota.reserve_request.assert_called_once()


def test_http_server_error(api, session):
    mock_response(session, {}, status=503)

    with pytest.raises(APIRequestError, match="503"):
        api.fetch_region(51.47, -0.45)


def test_network_timeout(api, session):
    session.get.side_effect = requests.Timeout()

    with pytest.raises(
        APIRequestError,
        match="network request failed",
    ):
        api.fetch_region(51.47, -0.45)


def test_invalid_json(api, session):
    response = mock_response(session, {})
    response.json.side_effect = ValueError("Invalid JSON")

    with pytest.raises(APIRequestError, match="invalid JSON"):
        api.fetch_region(51.47, -0.45)


def test_invalid_response_structure(api, session):
    mock_response(session, [])

    with pytest.raises(APIRequestError, match="structure"):
        api.fetch_region(51.47, -0.45)


def test_missing_aircraft_observations(api, session):
    mock_response(session, {"unexpected": []})

    with pytest.raises(
        APIRequestError,
        match="missing aircraft",
    ):
        api.fetch_region(51.47, -0.45)


def test_network_statistics_unmetered(api, session, quota):
    payload = {
        "global": {
            "aircraft": 10000,
            "beast": 6000,
            "mlat": 5000,
        }
    }

    mock_response(session, payload)

    assert api.fetch_network_statistics() == payload

    quota.reserve_request.assert_not_called()


def test_airports_reference_unmetered(api, session, quota):
    response = mock_response(session, {})

    response.content = (
        b"ident,latitude_deg,longitude_deg,icao_code,iata_code\n"
        b"EGLL,51.47,-0.45,EGLL,LHR"
    )

    result = api.fetch_airports()

    assert "EGLL" in result

    quota.reserve_request.assert_not_called()


def test_airlabs_disabled(api, session, quota):
    with pytest.raises(PermissionError):
        api.fetch_airlabs_routes()

    session.get.assert_not_called()
    quota.reserve_request.assert_not_called()


def test_request_pacing(api):
    api.last_request_at["adsb"] = 100.0

    with (
        patch(
            f"{MODULE}.api_client.time.monotonic",
            side_effect=[102.0, 105.0],
        ),
        patch(f"{MODULE}.api_client.time.sleep") as sleep,
    ):
        api._pace_request("adsb")

    sleep.assert_called_once_with(3.0)


# ============================================================
# AIRCRAFT SELECTION TESTS
# ============================================================


def test_aircraft_selection(observations):
    aircraft = {}

    select_aircraft(aircraft, observations)

    assert aircraft == {"407131": 0.1}


def test_aircraft_deduplication():
    aircraft = {}

    observations = [
        {
            "hex": "407131",
            "lat": 51.0,
            "lon": -6.0,
            "seen_pos": 5.0,
        },
        {
            "hex": "407131",
            "lat": 51.1,
            "lon": -6.1,
            "seen_pos": 0.2,
        },
    ]

    select_aircraft(aircraft, observations)

    assert len(aircraft) == 1
    assert aircraft["407131"] == 0.2


def test_invalid_aircraft_filtered():
    aircraft = {}

    observations = [
        {"hex": "invalid", "lat": 51, "lon": 0},
        {"hex": "407131", "lat": None, "lon": 0},
        {"hex": "407132", "lat": 100, "lon": 0},
        {"hex": "407133", "lat": 51, "lon": 200},
        None,
    ]

    select_aircraft(aircraft, observations)

    assert aircraft == {}


def test_aircraft_identifier_normalization():
    aircraft = {}

    select_aircraft(
        aircraft,
        [
            {
                "hex": " ABC123 ",
                "lat": 51,
                "lon": 0,
                "seen_pos": 1,
            }
        ],
    )

    assert "abc123" in aircraft


# ============================================================
# LAMBDA HANDLER TESTS
# ============================================================


@pytest.fixture
def runtime(settings, observations):
    with (
        patch(
            f"{MODULE}.handler.load_settings",
            return_value=settings,
        ),
        patch(f"{MODULE}.handler.boto3.client") as aws_client,
        patch(f"{MODULE}.handler.AviationAPIClient") as api_class,
        patch(f"{MODULE}.handler.EventPublisher") as publisher_class,
    ):
        dynamodb = aws_client.return_value
        api = api_class.return_value
        publisher = publisher_class.return_value

        api.fetch_region.return_value = {"ac": observations}

        api.fetch_trace.return_value = {"trace": [[0, 51.78, -6.56, 39000]]}

        api.fetch_network_statistics.return_value = {"global": {"aircraft": 10000}}

        api.fetch_airports.return_value = "ident,name\nEGLL,Heathrow"

        def publish(**kwargs):
            return {
                "event_id": str(uuid4()),
                "dataset": kwargs["dataset"],
                "source_id": kwargs["source_id"],
                "record_count": kwargs["record_count"],
                "payload_size_bytes": 1000,
                "event_size_bytes": 200,
            }

        publisher.publish.side_effect = publish

        yield dynamodb, api, publisher


def test_successful_producer_run(runtime):
    dynamodb, api, publisher = runtime

    result = lambda_handler({}, None)

    assert result["producer_status"] == "SUCCESS"
    assert result["expected_events"] == 3
    assert result["reported_records"] == 3
    assert result["unique_eligible_aircraft"] == 1

    assert publisher.publish.call_count == 3

    dynamodb.put_item.assert_called_once()
    dynamodb.update_item.assert_called_once()

    api.fetch_airports.assert_not_called()
    api.fetch_airlabs_routes.assert_not_called()


def test_optional_airport_refresh(runtime):
    _, api, publisher = runtime

    result = lambda_handler(
        {"refresh_airports": True},
        None,
    )

    assert result["producer_status"] == "SUCCESS"
    assert result["expected_events"] == 4
    assert publisher.publish.call_count == 4

    api.fetch_airports.assert_called_once()


def test_partial_producer_run(runtime):
    _, api, _ = runtime

    api.fetch_trace.side_effect = APIRequestError("Trace unavailable")

    result = lambda_handler({}, None)

    assert result["producer_status"] == "PARTIAL"
    assert result["expected_events"] == 2
    assert len(result["failures"]) == 1


def test_failed_producer_run(runtime):
    dynamodb, api, publisher = runtime

    api.fetch_region.side_effect = RateLimitError("Rate limit reached")

    with pytest.raises(
        RuntimeError,
        match="Producer execution failed",
    ):
        lambda_handler({}, None)

    publisher.publish.assert_not_called()

    arguments = dynamodb.update_item.call_args.kwargs

    assert arguments["ExpressionAttributeValues"][":status"] == {"S": "FAILED"}


def test_producer_deadline(runtime):
    _, api, publisher = runtime

    context = MagicMock()
    context.get_remaining_time_in_millis.return_value = 1000

    with pytest.raises(
        RuntimeError,
        match="Producer execution failed",
    ):
        lambda_handler({}, context)

    api.fetch_region.assert_not_called()
    publisher.publish.assert_not_called()


def test_invalid_invocation_type():
    with pytest.raises(TypeError, match="Invocation"):
        lambda_handler([], None)


def test_invalid_refresh_flag(runtime):
    with pytest.raises(TypeError, match="boolean"):
        lambda_handler(
            {"refresh_airports": "true"},
            None,
        )


def test_provided_run_id(runtime):
    run_id = str(uuid4())

    result = lambda_handler(
        {"run_id": run_id},
        None,
    )

    assert result["run_id"] == run_id


def test_pipeline_expected_event_tracking(runtime):
    dynamodb, _, _ = runtime

    result = lambda_handler({}, None)

    arguments = dynamodb.update_item.call_args.kwargs

    stored_ids = arguments["ExpressionAttributeValues"][":event_ids"]["L"]

    assert stored_ids == [{"S": event_id} for event_id in result["expected_event_ids"]]


def test_unexpected_publisher_failure(runtime):
    dynamodb, api, publisher = runtime

    publisher.publish.side_effect = RuntimeError("SQS unavailable")

    with pytest.raises(
        RuntimeError,
        match="Producer execution failed",
    ):
        lambda_handler({}, None)

    api.session.close.assert_called_once()

    arguments = dynamodb.update_item.call_args.kwargs

    assert arguments["ExpressionAttributeValues"][":status"] == {"S": "FAILED"}


def test_network_statistics_failure(runtime):
    _, api, _ = runtime

    api.fetch_network_statistics.side_effect = APIRequestError(
        "Network statistics unavailable"
    )

    result = lambda_handler({}, None)

    assert result["producer_status"] == "PARTIAL"
    assert result["expected_events"] == 2
    assert len(result["failures"]) == 1


def test_airport_reference_failure(runtime):
    _, api, _ = runtime

    api.fetch_airports.side_effect = APIRequestError("Airport reference unavailable")

    result = lambda_handler(
        {"refresh_airports": True},
        None,
    )

    assert result["producer_status"] == "PARTIAL"
    assert result["expected_events"] == 3
    assert len(result["failures"]) == 1
