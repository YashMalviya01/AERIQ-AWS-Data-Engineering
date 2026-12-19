"""Atomic API quota management using Amazon DynamoDB."""

from datetime import UTC, datetime, timedelta

import boto3
from botocore.exceptions import ClientError


class QuotaExceededError(RuntimeError):
    """Raised when an API request budget is exhausted."""


class QuotaManager:
    """Manage persistent API request counters."""

    def __init__(
        self,
        table_name: str,
        region: str = "ap-southeast-2",
        dynamodb_client=None,
    ):
        self.table_name = table_name
        self.client = dynamodb_client or boto3.client(
            "dynamodb",
            region_name=region,
        )

    @staticmethod
    def get_quota_window(
        provider: str,
        now: datetime,
    ) -> tuple[str, int]:

        if now.tzinfo is None:
            raise ValueError("Timestamp must be timezone-aware")

        now = now.astimezone(UTC)

        if provider == "adsb":
            window = now.strftime("%Y-%m-%d")

            end = now.replace(
                hour=0,
                minute=0,
                second=0,
                microsecond=0,
            ) + timedelta(days=1)

        elif provider == "airlabs":
            window = now.strftime("%Y-%m")

            if now.month == 12:
                end = datetime(
                    now.year + 1,
                    1,
                    1,
                    tzinfo=UTC,
                )
            else:
                end = datetime(
                    now.year,
                    now.month + 1,
                    1,
                    tzinfo=UTC,
                )

        else:
            raise ValueError(f"Unknown provider: {provider}")

        expires_at = int((end + timedelta(days=2)).timestamp())

        return f"{provider}#{window}", expires_at

    def reserve_request(
        self,
        provider: str,
        limit: int,
        now: datetime | None = None,
    ) -> int:
        """Atomically reserve one API request."""

        if limit <= 0:
            raise ValueError("Quota limit must be positive")

        now = now or datetime.now(UTC)

        quota_key, expires_at = self.get_quota_window(
            provider,
            now,
        )

        try:
            response = self.client.update_item(
                TableName=self.table_name,
                Key={
                    "quota_key": {"S": quota_key},
                },
                UpdateExpression=(
                    "SET request_count = "
                    "if_not_exists(request_count, :zero) + :one, "
                    "expires_at = :expiry, "
                    "updated_at = :updated, "
                    "quota_limit = :limit"
                ),
                ConditionExpression=(
                    "attribute_not_exists(request_count) OR request_count < :limit"
                ),
                ExpressionAttributeValues={
                    ":zero": {"N": "0"},
                    ":one": {"N": "1"},
                    ":limit": {"N": str(limit)},
                    ":expiry": {"N": str(expires_at)},
                    ":updated": {"S": now.isoformat()},
                },
                ReturnValues="ALL_NEW",
            )

        except ClientError as exc:
            error_code = exc.response["Error"]["Code"]

            if error_code == "ConditionalCheckFailedException":
                raise QuotaExceededError(f"{provider} quota exhausted") from exc

            raise

        return int(response["Attributes"]["request_count"]["N"])
