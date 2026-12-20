import json
from typing import Any

import boto3
from botocore.exceptions import ClientError

from src.api.config import APIConfig

DASHBOARD_KEY = "snapshots/latest/dashboard.json"
MAX_SNAPSHOT_BYTES = 4 * 1024 * 1024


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

        if not isinstance(dashboard, dict):
            raise InvalidDashboardError(
                "Dashboard snapshot must be a JSON object."
            )

        required_fields = {
            "schema_version",
            "execution_id",
            "generated_at",
            "data",
        }

        if not required_fields.issubset(dashboard):
            raise InvalidDashboardError(
                "Dashboard snapshot is missing required fields."
            )

        if dashboard["schema_version"] != "1.0":
            raise InvalidDashboardError(
                "Unsupported dashboard schema version."
            )

        if not isinstance(dashboard["data"], dict):
            raise InvalidDashboardError(
                "Invalid dashboard data structure."
            )

        return dashboard