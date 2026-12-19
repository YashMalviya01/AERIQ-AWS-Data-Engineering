"""Unit tests for secure producer configuration."""

from unittest.mock import MagicMock

import pytest

from src.ingestion.producer.settings import (
    get_airlabs_api_key,
    load_settings,
)

TEST_QUEUE_URL = "https://sqs.ap-southeast-2.amazonaws.com/123456789012/test-queue"


@pytest.fixture
def config():
    return {
        "adsb-daily-limit": "500",
        "airlabs-monthly-limit": "1000",
        "max-regional-requests": "20",
        "max-trace-requests": "10",
        "request-interval-seconds": "5",
        "airlabs-storage-allowed": "false",
    }


@pytest.fixture
def ssm(config, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "dev")
    monkeypatch.setenv("AWS_REGION", "ap-southeast-2")
    monkeypatch.setenv("DATA_BUCKET", "test-bucket")
    monkeypatch.setenv("SQS_QUEUE_URL", TEST_QUEUE_URL)
    monkeypatch.setenv("QUOTA_TABLE_NAME", "test-quotas")
    monkeypatch.setenv("PIPELINE_TABLE_NAME", "test-runs")

    client = MagicMock()

    def paginate(**kwargs):
        return [
            {
                "Parameters": [
                    {
                        "Name": f"/aeriq/dev/config/{key}",
                        "Value": value,
                    }
                    for key, value in config.items()
                ]
            }
        ]

    client.get_paginator.return_value.paginate.side_effect = paginate

    return client


def test_load_settings(ssm):
    settings = load_settings(ssm)

    assert settings.environment == "dev"
    assert settings.region == "ap-southeast-2"
    assert settings.data_bucket == "test-bucket"
    assert settings.queue_url == TEST_QUEUE_URL
    assert settings.quota_table == "test-quotas"
    assert settings.pipeline_table == "test-runs"
    assert settings.adsb_daily_limit == 500
    assert settings.airlabs_monthly_limit == 1000
    assert settings.max_regional_requests == 20
    assert settings.max_trace_requests == 10
    assert settings.request_interval_seconds == 5
    assert settings.airlabs_storage_allowed is False


def test_configuration_path(ssm):
    load_settings(ssm)

    ssm.get_paginator.assert_called_once_with("get_parameters_by_path")

    paginator = ssm.get_paginator.return_value

    paginator.paginate.assert_called_once_with(
        Path="/aeriq/dev/config/",
        Recursive=False,
        WithDecryption=False,
    )


def test_upper_quota_limits(ssm, config):
    config["adsb-daily-limit"] = "9999"
    config["airlabs-monthly-limit"] = "9999"
    config["max-regional-requests"] = "100"
    config["max-trace-requests"] = "100"

    settings = load_settings(ssm)

    assert settings.adsb_daily_limit == 500
    assert settings.airlabs_monthly_limit == 1000
    assert settings.max_regional_requests == 20
    assert settings.max_trace_requests == 10


def test_minimum_request_interval(ssm, config):
    config["request-interval-seconds"] = "1"

    settings = load_settings(ssm)

    assert settings.request_interval_seconds == 5


@pytest.mark.parametrize("value", ["0", "-1", "invalid"])
def test_invalid_quota(ssm, config, value):
    config["adsb-daily-limit"] = value

    with pytest.raises(ValueError):
        load_settings(ssm)


def test_invalid_storage_flag(ssm, config):
    config["airlabs-storage-allowed"] = "yes"

    with pytest.raises(
        ValueError,
        match="Invalid AirLabs storage",
    ):
        load_settings(ssm)


def test_missing_configuration(ssm, config):
    del config["adsb-daily-limit"]

    with pytest.raises(KeyError):
        load_settings(ssm)


def test_missing_environment_variable(ssm, monkeypatch):
    monkeypatch.delenv("DATA_BUCKET")

    with pytest.raises(KeyError):
        load_settings(ssm)


def test_missing_sqs_queue_url(ssm, monkeypatch):
    monkeypatch.delenv("SQS_QUEUE_URL")

    with pytest.raises(KeyError, match="SQS_QUEUE_URL"):
        load_settings(ssm)


def test_disabled_secret_access(ssm):
    settings = load_settings(ssm)

    with pytest.raises(PermissionError):
        get_airlabs_api_key(settings, ssm)

    ssm.get_parameter.assert_not_called()


def test_enabled_secret_access(ssm, config):
    config["airlabs-storage-allowed"] = "true"

    ssm.get_parameter.return_value = {
        "Parameter": {
            "Value": "mock-test-api-key",
        }
    }

    settings = load_settings(ssm)

    assert settings.airlabs_storage_allowed is True

    result = get_airlabs_api_key(settings, ssm)

    assert result == "mock-test-api-key"

    ssm.get_parameter.assert_called_once_with(
        Name="/aeriq/dev/secrets/airlabs-api-key",
        WithDecryption=True,
    )
