import json
from typing import Any

import boto3
from botocore.exceptions import ClientError

from src.api.config import APIConfig
from src.publishing.config import MAX_SNAPSHOT_BYTES
from src.publishing.validation import validate_snapshot

DASHBOARD_KEY = "snapshots/latest/dashboard.json"


class DashboardNotReadyError(Exception):
    pass


class InvalidDashboardError(Exception):
    pass


class DashboardService:
    def __init__(
        self,
        config: APIConfig,
        s3_client=None,
    ):
        self.config = config

        self.s3 = (
            s3_client
            if s3_client is not None
            else boto3.client(
                "s3",
                region_name=config.region,
            )
        )

    def get_dashboard(self) -> dict[str, Any]:
        try:
            result = self.s3.get_object(
                Bucket=self.config.dashboard_bucket,
                Key=DASHBOARD_KEY,
            )

        except ClientError as exc:
            code = exc.response.get(
                "Error", {}
            ).get("Code")

            if code in {
                "NoSuchKey",
                "NotFound",
                "404",
            }:
                raise DashboardNotReadyError(
                    "Dashboard data has not been published yet."
                ) from exc

            raise

        body = result["Body"]

        try:
            if result.get(
                "ContentLength", 0
            ) > MAX_SNAPSHOT_BYTES:
                raise InvalidDashboardError(
                    "Dashboard snapshot exceeds size limit."
                )

            payload = body.read(
                MAX_SNAPSHOT_BYTES + 1
            )

            if len(payload) > MAX_SNAPSHOT_BYTES:
                raise InvalidDashboardError(
                    "Dashboard snapshot exceeds size limit."
                )

        finally:
            body.close()

        try:
            dashboard = json.loads(payload)

        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise InvalidDashboardError(
                "Dashboard snapshot contains invalid JSON."
            ) from exc

        try:
            validate_snapshot(dashboard, require_public_policy=True)
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            raise InvalidDashboardError("Dashboard snapshot violates the shared contract.") from exc
        return dashboard
