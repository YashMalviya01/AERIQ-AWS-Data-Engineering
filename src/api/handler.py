import logging
from typing import Any

from botocore.exceptions import ClientError

from src.api.auth import (
    AuthenticationError,
    AuthorizationError,
    require_admin,
)
from src.api.config import APIConfig
from src.api.dashboard import (
    DashboardNotReadyError,
    DashboardService,
    InvalidDashboardError,
)
from src.api.pipeline import (
    InvalidExecutionIDError,
    PipelineBusyError,
    PipelineService,
)
from src.api.responses import error, success

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def lambda_handler(
    event: dict[str, Any],
    context: Any,
) -> dict[str, Any]:

    route = event.get("routeKey", "")
    request_id = getattr(
        context, "aws_request_id", "unknown"
    )

    logger.info(
        "API request: route=%s request_id=%s",
        route,
        request_id,
    )

    try:
        config = APIConfig.from_env()

        # Public health endpoint
        if route == "GET /api/v1/health":
            return success(
                {
                    "service": "AERIQ API",
                    "status": "healthy",
                    "environment": config.environment,
                    "version": "1.0.0",
                }
            )

        # Public dashboard endpoint
        if route == "GET /api/v1/dashboard":
            dashboard = DashboardService(config)
            return success(dashboard.get_dashboard())

        # Public pipeline summary
        if route == "GET /api/v1/pipeline/latest":
            pipeline = PipelineService(config)
            return success(
                pipeline.get_latest_execution()
            )

        # Protected pipeline execution endpoint
        if route == "POST /api/v1/pipeline/run":
            require_admin(event, config.admin_group)

            pipeline = PipelineService(config)
            result = pipeline.start_pipeline()

            logger.info(
                "Pipeline execution accepted: %s",
                result["execution_id"],
            )

            return success(result, status_code=202)

        # Protected execution status endpoint
        if route == "GET /api/v1/pipeline/status/{id}":
            require_admin(event, config.admin_group)

            parameters = event.get("pathParameters") or {}
            execution_id = parameters.get("id", "")

            pipeline = PipelineService(config)

            return success(
                pipeline.get_execution_status(
                    execution_id
                )
            )

        return error(
            404,
            "ROUTE_NOT_FOUND",
            "The requested API endpoint does not exist.",
        )

    except AuthenticationError:
        return error(
            401,
            "UNAUTHENTICATED",
            "A valid access token is required.",
        )

    except AuthorizationError:
        return error(
            403,
            "FORBIDDEN",
            "Administrator access required.",
        )

    except PipelineBusyError:
        return error(
            409,
            "PIPELINE_BUSY",
            "A pipeline execution is active "
            "or the execution lock is retained.",
        )

    except InvalidExecutionIDError:
        return error(
            400,
            "INVALID_EXECUTION_ID",
            "Invalid pipeline execution ID.",
        )

    except DashboardNotReadyError:
        return error(
            503,
            "DASHBOARD_NOT_READY",
            "Dashboard data has not been published yet.",
        )

    except InvalidDashboardError:
        logger.error(
            "Invalid dashboard snapshot: request_id=%s",
            request_id,
        )

        return error(
            503,
            "DASHBOARD_UNAVAILABLE",
            "Dashboard data is temporarily unavailable.",
        )

    except ClientError as exc:
        code = exc.response.get(
            "Error", {}
        ).get("Code", "Unknown")

        if code == "ExecutionDoesNotExist":
            return error(
                404,
                "EXECUTION_NOT_FOUND",
                "Pipeline execution was not found.",
            )

        if code == "ExecutionAlreadyExists":
            return error(
                409,
                "EXECUTION_CONFLICT",
                "A conflicting execution already exists.",
            )

        if code in {
            "ThrottlingException",
            "TooManyRequestsException",
            "ExecutionLimitExceeded",
            "SlowDown",
            "ServiceUnavailable",
        }:
            return error(
                503,
                "SERVICE_UNAVAILABLE",
                "Service temporarily unavailable. Try again later.",
            )

        logger.error(
            "AWS service error: code=%s request_id=%s",
            code,
            request_id,
        )

        return error(
            500,
            "INTERNAL_ERROR",
            "An internal service error occurred.",
        )

    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Unhandled API error: type=%s request_id=%s",
            type(exc).__name__,
            request_id,
        )

        return error(
            500,
            "INTERNAL_ERROR",
            "An unexpected error occurred.",
        )