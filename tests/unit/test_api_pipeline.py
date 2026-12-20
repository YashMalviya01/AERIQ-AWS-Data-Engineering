from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest

from src.api.config import APIConfig
from src.api.pipeline import (
    InvalidExecutionIDError,
    PipelineBusyError,
    PipelineService,
)


@pytest.fixture
def config():
    return APIConfig(
        environment="dev",
        region="ap-southeast-2",
        dashboard_bucket="test-dashboard",
        data_bucket="test-data",
        state_machine_arn=(
            "arn:aws:states:ap-southeast-2:"
            "123456789012:stateMachine:aeriq-dev-pipeline"
        ),
        execution_lock_table="test-lock-table",
        admin_group="aeriq-admins",
    )


@pytest.fixture
def service(config):
    stepfunctions = MagicMock()
    dynamodb = MagicMock()

    instance = PipelineService(
        config,
        stepfunctions_client=stepfunctions,
        dynamodb_resource=dynamodb,
    )

    instance.lock_table.get_item.return_value = {}
    stepfunctions.list_executions.return_value = {
        "executions": []
    }

    return instance


class TestExecutionLock:
    def test_no_lock(self, service):
        assert service.get_lock() is None

        service.lock_table.get_item.assert_called_once_with(
            Key={"lock_name": "aeriq-pipeline"},
            ConsistentRead=True,
        )

    def test_existing_lock(self, service):
        lock = {
            "lock_name": "aeriq-pipeline",
            "execution_id": "existing-execution",
        }

        service.lock_table.get_item.return_value = {
            "Item": lock
        }

        assert service.get_lock() == lock

    def test_pipeline_available(self, service):
        assert service.is_pipeline_running() is False

    def test_pipeline_locked(self, service):
        service.lock_table.get_item.return_value = {
            "Item": {"lock_name": "aeriq-pipeline"}
        }

        assert service.is_pipeline_running() is True

        service.stepfunctions.list_executions.assert_not_called()

    def test_running_execution_without_lock(self, service):
        service.stepfunctions.list_executions.return_value = {
            "executions": [{"status": "RUNNING"}]
        }

        assert service.is_pipeline_running() is True


class TestExecutionID:
    def test_generated_id(self, service):
        execution_id = service.generate_execution_id()

        assert execution_id.startswith("aeriq-api-")
        assert len(execution_id) <= 80

    def test_unique_execution_ids(self, service):
        ids = {
            service.generate_execution_id()
            for _ in range(100)
        }

        assert len(ids) == 100

    def test_valid_execution_arn(self, service):
        result = service.build_execution_arn("test-run-123")

        assert result == (
            "arn:aws:states:ap-southeast-2:"
            "123456789012:execution:"
            "aeriq-dev-pipeline:test-run-123"
        )

    @pytest.mark.parametrize(
        "execution_id",
        [
            "",
            None,
            123,
            "../test",
            "test/run",
            "test:run",
            "test run",
            "test*",
            "a" * 81,
        ],
    )
    def test_invalid_execution_id(
        self, service, execution_id
    ):
        with pytest.raises(InvalidExecutionIDError):
            service.build_execution_arn(execution_id)


class TestStartPipeline:
    def test_start_success(self, service):
        started_at = datetime.now(UTC)

        service.stepfunctions.start_execution.return_value = {
            "startDate": started_at
        }

        result = service.start_pipeline()

        assert result["status"] == "RUNNING"
        assert result["execution_id"].startswith("aeriq-api-")
        assert result["started_at"] == started_at.isoformat()

        service.stepfunctions.start_execution.assert_called_once_with(
            stateMachineArn=service.config.state_machine_arn,
            name=result["execution_id"],
            input="{}",
        )

    def test_reject_when_locked(self, service):
        service.lock_table.get_item.return_value = {
            "Item": {"lock_name": "aeriq-pipeline"}
        }

        with pytest.raises(PipelineBusyError):
            service.start_pipeline()

        service.stepfunctions.start_execution.assert_not_called()

    def test_reject_when_running(self, service):
        service.stepfunctions.list_executions.return_value = {
            "executions": [{"status": "RUNNING"}]
        }

        with pytest.raises(PipelineBusyError):
            service.start_pipeline()

        service.stepfunctions.start_execution.assert_not_called()


class TestExecutionStatus:
    def test_completed_execution(self, service):
        started_at = datetime.now(UTC)
        completed_at = started_at + timedelta(seconds=120)

        service.stepfunctions.describe_execution.return_value = {
            "name": "test-run",
            "status": "SUCCEEDED",
            "startDate": started_at,
            "stopDate": completed_at,
        }

        result = service.get_execution_status("test-run")

        assert result["execution_id"] == "test-run"
        assert result["status"] == "SUCCEEDED"
        assert result["duration_seconds"] == 120
        assert result["started_at"] == started_at.isoformat()
        assert result["completed_at"] == completed_at.isoformat()

    def test_running_execution(self, service):
        started_at = datetime.now(UTC) - timedelta(seconds=10)

        result = service.serialize_execution(
            {
                "name": "running-test",
                "status": "RUNNING",
                "startDate": started_at,
            }
        )

        assert result["status"] == "RUNNING"
        assert result["completed_at"] is None
        assert result["duration_seconds"] >= 10

    def test_sensitive_fields_excluded(self, service):
        result = service.serialize_execution(
            {
                "name": "failed-test",
                "status": "FAILED",
                "executionArn": "private-arn",
                "input": "private-input",
                "output": "private-output",
                "error": "internal-error",
                "cause": "internal-cause",
            }
        )

        assert set(result) == {
            "execution_id",
            "status",
            "started_at",
            "completed_at",
            "duration_seconds",
        }

    def test_invalid_id_does_not_call_aws(self, service):
        with pytest.raises(InvalidExecutionIDError):
            service.get_execution_status("../invalid")

        service.stepfunctions.describe_execution.assert_not_called()


class TestLatestExecution:
    def test_no_executions(self, service):
        result = service.get_latest_execution()

        assert result == {
            "execution_id": None,
            "status": "NOT_STARTED",
            "started_at": None,
            "completed_at": None,
            "duration_seconds": None,
        }

    def test_latest_execution(self, service):
        service.stepfunctions.list_executions.return_value = {
            "executions": [
                {
                    "name": "latest-run",
                    "status": "SUCCEEDED",
                }
            ]
        }

        result = service.get_latest_execution()

        assert result["execution_id"] == "latest-run"
        assert result["status"] == "SUCCEEDED"

        service.stepfunctions.list_executions.assert_called_once_with(
            stateMachineArn=service.config.state_machine_arn,
            maxResults=1,
        )