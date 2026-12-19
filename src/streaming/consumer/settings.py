"""Runtime configuration for the AERIQ SQS consumer."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Immutable consumer runtime configuration."""

    environment: str
    region: str
    data_bucket: str
    pipeline_table: str
    aircraft_state_table: str
    max_payload_bytes: int
    aircraft_state_ttl_seconds: int
    airlabs_storage_allowed: bool


def load_settings() -> Settings:
    """Load and validate Lambda environment variables."""

    environment = os.environ.get("ENVIRONMENT", "dev")

    region = os.environ.get(
        "AWS_REGION",
        "ap-southeast-2",
    )

    max_payload_bytes = int(os.environ.get("MAX_PAYLOAD_BYTES", "52428800"))

    aircraft_state_ttl_seconds = int(
        os.environ.get("AIRCRAFT_STATE_TTL_SECONDS", "86400")
    )

    storage_flag = (
        os.environ.get(
            "AIRLABS_STORAGE_ALLOWED",
            "false",
        )
        .strip()
        .lower()
    )

    if environment != "dev":
        raise ValueError("Unsupported environment")

    if max_payload_bytes <= 0:
        raise ValueError("MAX_PAYLOAD_BYTES must be positive")

    if max_payload_bytes > 52428800:
        raise ValueError("Payload limit cannot exceed 50 MiB")

    if aircraft_state_ttl_seconds <= 0:
        raise ValueError("Aircraft state TTL must be positive")

    if storage_flag not in {"true", "false"}:
        raise ValueError("Invalid AirLabs storage configuration")

    def required_env(name: str) -> str:
        value = os.environ[name].strip()

        if not value:
            raise ValueError(f"{name} cannot be empty")

        return value

    return Settings(
        environment=environment,
        region=region,
        data_bucket=required_env("DATA_BUCKET"),
        pipeline_table=required_env("PIPELINE_TABLE_NAME"),
        aircraft_state_table=required_env("AIRCRAFT_STATE_TABLE_NAME"),
        max_payload_bytes=max_payload_bytes,
        aircraft_state_ttl_seconds=aircraft_state_ttl_seconds,
        airlabs_storage_allowed=storage_flag == "true",
    )
