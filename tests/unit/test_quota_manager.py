"""Unit tests for atomic API quota management."""

from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

from src.ingestion.producer.quota_manager import (
    QuotaExceededError,
    QuotaManager,
)


@pytest.fixture
def dynamodb():
    return MagicMock()


@pytest.fixture
def manager(dynamodb):
    return QuotaManager(
        table_name="aeriq-dev-api-quotas",
        dynamodb_client=dynamodb,
    )


def test_adsb_daily_window(manager):
    now = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)

    key, expiry = manager.get_quota_window("adsb", now)

    assert key == "adsb#2026-12-19"
    assert expiry > now.timestamp()


def test_airlabs_monthly_window(manager):
    now = datetime(2026, 12, 19, tzinfo=UTC)

    key, expiry = manager.get_quota_window("airlabs", now)

    assert key == "airlabs#2026-12"
    assert expiry > now.timestamp()


def test_monthly_year_rollover(manager):
    now = datetime(2026, 12, 31, tzinfo=UTC)

    _, expiry = manager.get_quota_window("airlabs", now)

    expected = datetime(2027, 1, 3, tzinfo=UTC)

    assert expiry == int(expected.timestamp())


def test_unknown_provider(manager):
    with pytest.raises(ValueError, match="Unknown provider"):
        manager.get_quota_window(
            "unknown",
            datetime.now(UTC),
        )


def test_naive_timestamp_rejected(manager):
    with pytest.raises(ValueError, match="timezone-aware"):
        manager.get_quota_window(
            "adsb",
            datetime(2026, 12, 19),
        )


def test_invalid_quota_limit(manager):
    with pytest.raises(ValueError, match="positive"):
        manager.reserve_request("adsb", 0)


def test_successful_reservation(manager, dynamodb):
    dynamodb.update_item.return_value = {
        "Attributes": {
            "request_count": {"N": "1"},
        },
    }

    count = manager.reserve_request(
        provider="adsb",
        limit=500,
    )

    assert count == 1

    dynamodb.update_item.assert_called_once()


def test_atomic_condition(manager, dynamodb):
    dynamodb.update_item.return_value = {
        "Attributes": {
            "request_count": {"N": "500"},
        },
    }

    count = manager.reserve_request("adsb", 500)

    arguments = dynamodb.update_item.call_args.kwargs

    assert count == 500
    assert "request_count < :limit" in (arguments["ConditionExpression"])
    assert arguments["ExpressionAttributeValues"][":limit"] == {"N": "500"}


def test_quota_exhausted(manager, dynamodb):
    dynamodb.update_item.side_effect = ClientError(
        {
            "Error": {
                "Code": "ConditionalCheckFailedException",
                "Message": "Quota exhausted",
            },
        },
        "UpdateItem",
    )

    with pytest.raises(QuotaExceededError):
        manager.reserve_request("adsb", 500)


def test_aws_error_propagates(manager, dynamodb):
    dynamodb.update_item.side_effect = ClientError(
        {
            "Error": {
                "Code": "AccessDeniedException",
                "Message": "Access denied",
            },
        },
        "UpdateItem",
    )

    with pytest.raises(ClientError):
        manager.reserve_request("adsb", 500)
