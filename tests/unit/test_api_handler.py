import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError

from src.api import handler
from src.api.auth import (
    AuthenticationError,
    AuthorizationError,
)
from src.api.config import APIConfig
from src.api.dashboard import (
    DashboardNotReadyError,
    InvalidDashboardError,
)
from src.api.pipeline import (
    InvalidExecutionIDError,
    PipelineBusyError,
)


@pytest.fixture
def config():
    return APIConfig(
        environment="dev",
        region="ap-southeast-2",
        dashboard_bucket="test-dashboard-bucket",
        data_bucket="test-data-bucket",
        state_machine_arn=(
            "arn:aws:states:ap-southeast-2:123456789012:stateMachine:aeriq-test"
        ),
        execution_lock_table="test-execution-lock",
        admin_group="aeriq-admins",
    )


@pytest.fixture
def context():
    return SimpleNamespace(aws_request_id="test-request-id")


@pytest.fixture
def dependencies(monkeypatch, config):
    config_loader = Mock(return_value=config)
    dashboard = Mock()
    pipeline = Mock()
    authorize = Mock()

    dashboard_factory = Mock(return_value=dashboard)
    pipeline_factory = Mock(return_value=pipeline)

    monkeypatch.setattr(
        handler.APIConfig,
        "from_env",
        config_loader,
    )
    monkeypatch.setattr(
        handler,
        "DashboardService",
        dashboard_factory,
    )
    monkeypatch.setattr(
        handler,
        "PipelineService",
        pipeline_factory,
    )
    monkeypatch.setattr(
        handler,
        "require_admin",
        authorize,
    )

    return SimpleNamespace(
        config_loader=config_loader,
        dashboard=dashboard,
        pipeline=pipeline,
        authorize=authorize,
        dashboard_factory=dashboard_factory,
        pipeline_factory=pipeline_factory,
    )


def make_event(route, path_parameters=None):
    event = {"routeKey": route}

    if path_parameters is not None:
        event["pathParameters"] = path_parameters

    return event


def assert_success(response, status_code, data):
    assert response["statusCode"] == status_code
    assert json.loads(response["body"]) == {
        "success": True,
        "data": data,
    }


def assert_error(response, status_code, code):
    assert response["statusCode"] == status_code

    body = json.loads(response["body"])

    assert body["success"] is False
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)
    assert body["error"]["message"]


class TestPublicEndpoints:
    def test_health(self, dependencies, context):
        event = make_event("GET /api/v1/health")

        response = handler.lambda_handler(event, context)

        assert_success(
            response,
            200,
            {
                "service": "AERIQ API",
                "status": "healthy",
                "environment": "dev",
                "version": "1.0.0",
            },
        )

        dependencies.authorize.assert_not_called()
        dependencies.dashboard_factory.assert_not_called()
        dependencies.pipeline_factory.assert_not_called()

    def test_dashboard(self, dependencies, config, context):
        payload = {
            "schema_version": "1.0",
            "execution_id": "test-execution",
            "generated_at": "2026-12-20T00:00:00Z",
            "data": {"total_records": 100},
        }

        dependencies.dashboard.get_dashboard.return_value = payload

        response = handler.lambda_handler(
            make_event("GET /api/v1/dashboard"),
            context,
        )

        assert_success(response, 200, payload)

        dependencies.dashboard_factory.assert_called_once_with(config)
        dependencies.dashboard.get_dashboard.assert_called_once_with()
        dependencies.authorize.assert_not_called()

    def test_latest_pipeline(self, dependencies, config, context):
        payload = {
            "execution_id": "test-execution",
            "status": "SUCCEEDED",
        }

        dependencies.pipeline.get_latest_execution.return_value = payload

        response = handler.lambda_handler(
            make_event("GET /api/v1/pipeline/latest"),
            context,
        )

        assert_success(response, 200, payload)

        dependencies.pipeline_factory.assert_called_once_with(config)
        dependencies.pipeline.get_latest_execution.assert_called_once_with()
        dependencies.authorize.assert_not_called()


class TestProtectedEndpoints:
    def test_start_pipeline(self, dependencies, config, context):
        event = make_event("POST /api/v1/pipeline/run")

        payload = {
            "execution_id": "test-execution",
            "status": "RUNNING",
        }

        dependencies.pipeline.start_pipeline.return_value = payload

        response = handler.lambda_handler(event, context)

        assert_success(response, 202, payload)

        dependencies.authorize.assert_called_once_with(
            event,
            config.admin_group,
        )
        dependencies.pipeline_factory.assert_called_once_with(config)
        dependencies.pipeline.start_pipeline.assert_called_once_with()

    def test_execution_status(self, dependencies, config, context):
        event = make_event(
            "GET /api/v1/pipeline/status/{id}",
            {"id": "test-execution"},
        )

        payload = {
            "execution_id": "test-execution",
            "status": "SUCCEEDED",
        }

        dependencies.pipeline.get_execution_status.return_value = payload

        response = handler.lambda_handler(event, context)

        assert_success(response, 200, payload)

        dependencies.authorize.assert_called_once_with(
            event,
            config.admin_group,
        )
        dependencies.pipeline_factory.assert_called_once_with(config)
        dependencies.pipeline.get_execution_status.assert_called_once_with(
            "test-execution"
        )

    @pytest.mark.parametrize(
        "route",
        [
            "POST /api/v1/pipeline/run",
            "GET /api/v1/pipeline/status/{id}",
        ],
    )
    def test_unauthenticated(self, dependencies, context, route):
        dependencies.authorize.side_effect = AuthenticationError("Missing token")

        response = handler.lambda_handler(
            make_event(route),
            context,
        )

        assert_error(response, 401, "UNAUTHENTICATED")

        dependencies.pipeline_factory.assert_not_called()

    @pytest.mark.parametrize(
        "route",
        [
            "POST /api/v1/pipeline/run",
            "GET /api/v1/pipeline/status/{id}",
        ],
    )
    def test_forbidden(self, dependencies, context, route):
        dependencies.authorize.side_effect = AuthorizationError("Access denied")

        response = handler.lambda_handler(
            make_event(route),
            context,
        )

        assert_error(response, 403, "FORBIDDEN")

        dependencies.pipeline_factory.assert_not_called()

    @pytest.mark.parametrize(
        "parameters",
        [None, {}, {"id": ""}],
    )
    def test_missing_execution_id(self, dependencies, context, parameters):
        dependencies.pipeline.get_execution_status.side_effect = (
            InvalidExecutionIDError("Invalid ID")
        )

        response = handler.lambda_handler(
            make_event(
                "GET /api/v1/pipeline/status/{id}",
                parameters,
            ),
            context,
        )

        assert_error(
            response,
            400,
            "INVALID_EXECUTION_ID",
        )

        dependencies.pipeline.get_execution_status.assert_called_once_with("")


class TestRouting:
    @pytest.mark.parametrize(
        "event",
        [
            {"routeKey": "GET /api/v1/unknown"},
            {"routeKey": "DELETE /api/v1/dashboard"},
            {"routeKey": ""},
            {},
        ],
    )
    def test_unknown_route(self, dependencies, context, event):
        response = handler.lambda_handler(event, context)

        assert_error(response, 404, "ROUTE_NOT_FOUND")

        dependencies.authorize.assert_not_called()
        dependencies.pipeline_factory.assert_not_called()
        dependencies.dashboard_factory.assert_not_called()


class TestDomainErrors:
    def test_pipeline_busy(self, dependencies, context):
        dependencies.pipeline.start_pipeline.side_effect = PipelineBusyError(
            "Pipeline is busy"
        )

        response = handler.lambda_handler(
            make_event("POST /api/v1/pipeline/run"),
            context,
        )

        assert_error(response, 409, "PIPELINE_BUSY")

    def test_invalid_execution_id(self, dependencies, context):
        dependencies.pipeline.get_execution_status.side_effect = (
            InvalidExecutionIDError("Invalid execution ID")
        )

        response = handler.lambda_handler(
            make_event(
                "GET /api/v1/pipeline/status/{id}",
                {"id": "invalid-id"},
            ),
            context,
        )

        assert_error(
            response,
            400,
            "INVALID_EXECUTION_ID",
        )

    def test_dashboard_not_ready(self, dependencies, context):
        dependencies.dashboard.get_dashboard.side_effect = DashboardNotReadyError(
            "Snapshot missing"
        )

        response = handler.lambda_handler(
            make_event("GET /api/v1/dashboard"),
            context,
        )

        assert_error(
            response,
            503,
            "DASHBOARD_NOT_READY",
        )

    def test_invalid_dashboard(self, dependencies, context):
        dependencies.dashboard.get_dashboard.side_effect = InvalidDashboardError(
            "Invalid snapshot"
        )

        response = handler.lambda_handler(
            make_event("GET /api/v1/dashboard"),
            context,
        )

        assert_error(
            response,
            503,
            "DASHBOARD_UNAVAILABLE",
        )


class TestAWSErrors:
    @pytest.mark.parametrize(
        ("aws_code", "status_code", "error_code"),
        [
            (
                "ExecutionDoesNotExist",
                404,
                "EXECUTION_NOT_FOUND",
            ),
            (
                "ExecutionAlreadyExists",
                409,
                "EXECUTION_CONFLICT",
            ),
            (
                "ThrottlingException",
                503,
                "SERVICE_UNAVAILABLE",
            ),
            (
                "TooManyRequestsException",
                503,
                "SERVICE_UNAVAILABLE",
            ),
            (
                "ExecutionLimitExceeded",
                503,
                "SERVICE_UNAVAILABLE",
            ),
            (
                "SlowDown",
                503,
                "SERVICE_UNAVAILABLE",
            ),
            (
                "ServiceUnavailable",
                503,
                "SERVICE_UNAVAILABLE",
            ),
            (
                "AccessDeniedException",
                500,
                "INTERNAL_ERROR",
            ),
            (
                "InternalServerError",
                500,
                "INTERNAL_ERROR",
            ),
            (
                "UnknownError",
                500,
                "INTERNAL_ERROR",
            ),
        ],
    )
    def test_aws_error_mapping(
        self,
        dependencies,
        context,
        aws_code,
        status_code,
        error_code,
    ):
        dependencies.pipeline.get_execution_status.side_effect = ClientError(
            {
                "Error": {
                    "Code": aws_code,
                    "Message": "Sensitive AWS error details",
                }
            },
            "DescribeExecution",
        )

        response = handler.lambda_handler(
            make_event(
                "GET /api/v1/pipeline/status/{id}",
                {"id": "test-execution"},
            ),
            context,
        )

        assert_error(
            response,
            status_code,
            error_code,
        )

        assert "Sensitive AWS error details" not in response["body"]


class TestInternalErrors:
    def test_unexpected_exception(self, dependencies, context):
        dependencies.dashboard.get_dashboard.side_effect = RuntimeError(
            "Sensitive internal information"
        )

        response = handler.lambda_handler(
            make_event("GET /api/v1/dashboard"),
            context,
        )

        assert_error(response, 500, "INTERNAL_ERROR")

        assert "Sensitive internal information" not in response["body"]

    def test_configuration_failure(self, dependencies, context):
        dependencies.config_loader.side_effect = KeyError("DASHBOARD_BUCKET")

        response = handler.lambda_handler(
            make_event("GET /api/v1/health"),
            context,
        )

        assert_error(response, 500, "INTERNAL_ERROR")

        assert "DASHBOARD_BUCKET" not in response["body"]

    def test_missing_context(self, dependencies):
        response = handler.lambda_handler(
            make_event("GET /api/v1/health"),
            None,
        )

        assert response["statusCode"] == 200


class TestResponseContract:
    @pytest.mark.parametrize(
        ("route", "status_code"),
        [
            ("GET /api/v1/health", 200),
            ("GET /api/v1/unknown", 404),
        ],
    )
    def test_response_headers(
        self,
        dependencies,
        context,
        route,
        status_code,
    ):
        response = handler.lambda_handler(
            make_event(route),
            context,
        )

        assert response["statusCode"] == status_code

        assert response["headers"] == {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        }

        assert response["isBase64Encoded"] is False

        assert isinstance(response["body"], str)
        assert isinstance(
            json.loads(response["body"]),
            dict,
        )
