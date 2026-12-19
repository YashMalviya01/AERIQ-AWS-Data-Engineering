"""Secure runtime configuration using AWS SSM Parameter Store."""

import os
from dataclasses import dataclass

import boto3


@dataclass(frozen=True)
class Settings:
    environment: str
    region: str
    data_bucket: str
    stream_name: str
    quota_table: str
    pipeline_table: str
    adsb_daily_limit: int
    airlabs_monthly_limit: int
    max_regional_requests: int
    max_trace_requests: int
    request_interval_seconds: int
    airlabs_storage_allowed: bool


def load_settings(ssm_client=None) -> Settings:
    """Load and validate runtime configuration."""

    environment = os.getenv("ENVIRONMENT", "dev")
    region = os.getenv("AWS_REGION", "ap-southeast-2")

    ssm = ssm_client or boto3.client(
        "ssm",
        region_name=region,
    )

    config_path = f"/aeriq/{environment}/config/"
    config = {}

    paginator = ssm.get_paginator("get_parameters_by_path")

    for page in paginator.paginate(
        Path=config_path,
        Recursive=False,
        WithDecryption=False,
    ):
        for parameter in page.get("Parameters", []):
            name = parameter["Name"].rsplit("/", 1)[-1]
            config[name] = parameter["Value"]

    def positive_int(name: str) -> int:
        value = int(config[name])

        if value <= 0:
            raise ValueError(f"Invalid configuration: {name}")

        return value

    storage_allowed = config["airlabs-storage-allowed"].lower()

    if storage_allowed not in {"true", "false"}:
        raise ValueError("Invalid AirLabs storage configuration")

    return Settings(
        environment=environment,
        region=region,
        data_bucket=os.environ["DATA_BUCKET"],
        stream_name=os.environ["KINESIS_STREAM_NAME"],
        quota_table=os.environ["QUOTA_TABLE_NAME"],
        pipeline_table=os.environ["PIPELINE_TABLE_NAME"],
        adsb_daily_limit=min(positive_int("adsb-daily-limit"), 500),
        airlabs_monthly_limit=min(positive_int("airlabs-monthly-limit"), 1000),
        max_regional_requests=min(positive_int("max-regional-requests"), 20),
        max_trace_requests=min(positive_int("max-trace-requests"), 10),
        request_interval_seconds=max(positive_int("request-interval-seconds"), 5),
        airlabs_storage_allowed=storage_allowed == "true",
    )


def get_airlabs_api_key(
    settings: Settings,
    ssm_client=None,
) -> str:
    """Retrieve the secret only when AirLabs storage is enabled."""

    if not settings.airlabs_storage_allowed:
        raise PermissionError("AirLabs storage is disabled")

    ssm = ssm_client or boto3.client(
        "ssm",
        region_name=settings.region,
    )

    response = ssm.get_parameter(
        Name=(f"/aeriq/{settings.environment}/secrets/airlabs-api-key"),
        WithDecryption=True,
    )

    return response["Parameter"]["Value"]
