import json
import re
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import boto3

from src.api.config import APIConfig

EXECUTION_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
LOCK_NAME = "aeriq-pipeline"


class PipelineBusyError(Exception):
    pass


class InvalidExecutionIDError(Exception):
    pass


class PipelineService:
    def __init__(
        self,
        config: APIConfig,
        stepfunctions_client=None,
        dynamodb_resource=None,
    ):
        self.config = config

        self.stepfunctions = (
            stepfunctions_client
            if stepfunctions_client is not None
            else boto3.client(
                "stepfunctions",
                region_name=config.region,
            )
        )

        dynamodb = (
            dynamodb_resource
            if dynamodb_resource is not None
            else boto3.resource(
                "dynamodb",
                region_name=config.region,
            )
        )

        self.lock_table = dynamodb.Table(
            config.execution_lock_table
        )

    def get_lock(self) -> dict[str, Any] | None:
        result = self.lock_table.get_item(
            Key={"lock_name": LOCK_NAME},
            ConsistentRead=True,
        )

        return result.get("Item")

    def is_pipeline_running(self) -> bool:
        if self.get_lock() is not None:
            return True

        result = self.stepfunctions.list_executions(
            stateMachineArn=self.config.state_machine_arn,
            statusFilter="RUNNING",
            maxResults=1,
        )

        return bool(result.get("executions", []))

    @staticmethod
    def generate_execution_id() -> str:
        timestamp = datetime.now(UTC).strftime(
            "%Y%m%d-%H%M%S"
        )

        suffix = uuid4().hex[:8]

        return f"aeriq-api-{timestamp}-{suffix}"

    def build_execution_arn(
        self,
        execution_id: str,
    ) -> str:
        if not isinstance(
            execution_id, str
        ) or not EXECUTION_ID_PATTERN.fullmatch(
            execution_id
        ):
            raise InvalidExecutionIDError(
                "Invalid pipeline execution ID."
            )

        prefix = self.config.state_machine_arn.replace(
            ":stateMachine:",
            ":execution:",
            1,
        )

        return f"{prefix}:{execution_id}"

    @staticmethod
    def serialize_execution(
        execution: dict[str, Any],
    ) -> dict[str, Any]:
        started_at = execution.get("startDate")
        stopped_at = execution.get("stopDate")

        duration_seconds = None

        if started_at is not None:
            end_time = stopped_at or datetime.now(UTC)

            duration_seconds = round(
                max(
                    0,
                    (end_time - started_at).total_seconds(),
                ),
                2,
            )

        return {
            "execution_id": execution.get("name"),
            "status": execution.get("status"),
            "started_at": (
                started_at.isoformat()
                if started_at is not None
                else None
            ),
            "completed_at": (
                stopped_at.isoformat()
                if stopped_at is not None
                else None
            ),
            "duration_seconds": duration_seconds,
        }

    def start_pipeline(self) -> dict[str, Any]:
        if self.is_pipeline_running():
            raise PipelineBusyError(
                "A pipeline execution is active "
                "or the execution lock is retained."
            )

        execution_id = self.generate_execution_id()

        result = self.stepfunctions.start_execution(
            stateMachineArn=self.config.state_machine_arn,
            name=execution_id,
            input=json.dumps({}),
        )

        return {
            "execution_id": execution_id,
            "status": "RUNNING",
            "started_at": result["startDate"].isoformat(),
        }

    def get_execution_status(
        self,
        execution_id: str,
    ) -> dict[str, Any]:
        execution_arn = self.build_execution_arn(
            execution_id
        )

        result = self.stepfunctions.describe_execution(
            executionArn=execution_arn,
        )

        return self.serialize_execution(result)

    def get_latest_execution(self) -> dict[str, Any]:
        result = self.stepfunctions.list_executions(
            stateMachineArn=self.config.state_machine_arn,
            maxResults=1,
        )

        executions = result.get("executions", [])

        if not executions:
            return {
                "execution_id": None,
                "status": "NOT_STARTED",
                "started_at": None,
                "completed_at": None,
                "duration_seconds": None,
            }

        return self.serialize_execution(executions[0])