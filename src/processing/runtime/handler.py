"""AWS Lambda runtime for AERIQ Athena processing."""

import logging
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from src.processing.runtime.config import PROJECT_ROOT
from src.processing.runtime.deadline import (
    CANCELLATION_BUFFER_SECONDS,
    DEADLINE_ENV_VAR,
)
from src.processing.runtime.manifest import ManifestManager

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

TIMEOUT_BUFFER_SECONDS = 60

STAGES = {
    "normalize_bronze": {
        "module": "src.processing.athena.normalize_bronze",
        "environment_argument": False,
        "dependencies": (),
        "report": None,
        "publish": False,
    },
    "register_bronze": {
        "module": "src.processing.athena.bronze_catalog",
        "environment_argument": True,
        "dependencies": (),
        "report": None,
        "publish": False,
    },
    "validate_bronze": {
        "module": "src.processing.athena.validate_bronze",
        "environment_argument": True,
        "dependencies": (),
        "report": "athena_bronze_validation.json",
        "publish": False,
    },
    "test_silver_sql": {
        "module": "scripts.athena.test_silver_sql",
        "environment_argument": True,
        "dependencies": (
            "athena_bronze_validation.json",
        ),
        "report": "athena_silver_sql_test.json",
        "publish": False,
    },
    "silver_etl": {
        "module": "src.processing.athena.silver_etl",
        "environment_argument": True,
        "dependencies": (
            "athena_silver_sql_test.json",
        ),
        "report": "athena_silver_metrics.json",
        "publish": False,
    },
    "validate_silver": {
        "module": "src.processing.athena.validate_silver",
        "environment_argument": True,
        "dependencies": (
            "athena_silver_metrics.json",
        ),
        "report": "athena_silver_validation.json",
        "publish": True,
    },
    "gold_etl": {
        "module": "src.processing.athena.gold_etl",
        "environment_argument": True,
        "dependencies": (
            "athena_silver_metrics.json",
            "athena_silver_validation.json",
        ),
        "report": "athena_gold_metrics.json",
        "publish": False,
    },
    "validate_gold": {
        "module": "src.processing.athena.validate_gold",
        "environment_argument": True,
        "dependencies": (
            "athena_gold_metrics.json",
        ),
        "report": "athena_gold_validation.json",
        "publish": True,
    },
}


def validate_event(event):
    """Validate the incoming Step Functions payload."""

    if not isinstance(event, dict):
        raise TypeError("Event must be a dictionary.")

    execution_id = event.get("execution_id")
    stage = event.get("stage")

    if not isinstance(execution_id, str) or not execution_id:
        raise ValueError("execution_id is required.")

    if not isinstance(stage, str) or stage not in STAGES:
        raise ValueError(f"Unsupported processing stage: {stage}")

    return execution_id, stage


def build_command(stage, bucket, region, environment):
    """Construct a processing module command."""

    config = STAGES[stage]

    command = [
        sys.executable,
        "-m",
        config["module"],
        "--DATA_BUCKET",
        bucket,
        "--REGION",
        region,
    ]

    if config["environment_argument"]:
        command.extend([
            "--ENVIRONMENT",
            environment,
        ])

    if config["publish"]:
        command.append("--PUBLISH")

    return command


def build_runtime_environment(output_dir):
    """Create an isolated subprocess environment."""

    runtime_env = os.environ.copy()

    runtime_env["AERIQ_OUTPUT_DIR"] = str(output_dir)

    runtime_env["PYTHONUNBUFFERED"] = "1"

    runtime_env["PYTHONPATH"] = str(PROJECT_ROOT)

    runtime_env.pop("AWS_PROFILE", None)
    runtime_env.pop("AWS_DEFAULT_PROFILE", None)
    runtime_env.pop(DEADLINE_ENV_VAR, None)

    return runtime_env


def remaining_timeout(context):
    """Reserve execution time for report persistence."""

    remaining_seconds = (
        context.get_remaining_time_in_millis() // 1000
    )

    timeout = remaining_seconds - TIMEOUT_BUFFER_SECONDS

    if timeout <= 0:
        raise TimeoutError(
            "Insufficient Lambda execution time."
        )

    return timeout


def validate_report(report, filename):
    """Require successful processing reports."""

    if report.get("status") != "SUCCESS":
        raise RuntimeError(
            f"Processing report failed: {filename}"
        )

    if filename in (
        "athena_silver_validation.json",
        "athena_gold_validation.json",
    ) and (
        report.get("publication_status") != "SUCCESS"
        or report.get("checks_failed") != 0
    ):
        raise RuntimeError(
            f"Publication gate failed: {filename}"
        )


def restore_dependencies(manager, stage, output_dir):
    """Restore reports belonging to the current execution."""

    for filename in STAGES[stage]["dependencies"]:

        report = manager.read(filename)

        validate_report(report, filename)

        manager.download_file(
            filename,
            output_dir,
        )

        logger.info(
            "Restored dependency: %s",
            filename,
        )


def persist_report(manager, stage, output_dir):
    """Upload a generated report when available."""

    filename = STAGES[stage]["report"]

    if filename is None:
        return None

    path = output_dir / filename

    if not path.is_file():
        return None

    return manager.upload_file(path)


def lambda_handler(event, context):
    """Execute one AERIQ processing stage."""

    execution_id, stage = validate_event(event)

    bucket = os.environ["DATA_BUCKET"]

    region = os.getenv(
        "AWS_REGION",
        "ap-southeast-2",
    )

    environment = os.getenv(
        "ENVIRONMENT",
        "dev",
    )

    manager = ManifestManager(
        bucket=bucket,
        execution_id=execution_id,
    )

    started_at = datetime.now(UTC)

    logger.info(
        "Starting execution=%s stage=%s",
        execution_id,
        stage,
    )

    with TemporaryDirectory(
        prefix="aeriq-processing-",
        dir="/tmp",
    ) as directory:

        output_dir = Path(directory)

        restore_dependencies(
            manager,
            stage,
            output_dir,
        )

        command = build_command(
            stage,
            bucket,
            region,
            environment,
        )

        runtime_env = build_runtime_environment(
            output_dir,
        )

        timeout = remaining_timeout(context)

        if timeout <= CANCELLATION_BUFFER_SECONDS:
            raise TimeoutError(
                "Insufficient time for Athena processing."
            )

        query_budget = (
            timeout - CANCELLATION_BUFFER_SECONDS
        )

        query_deadline = (
            time.monotonic() + query_budget
        )

        runtime_env[DEADLINE_ENV_VAR] = str(
            query_deadline
        )

        logger.info(
            "Runtime budget: subprocess=%ss "
            "processing=%ss cancellation=%ss "
            "report_persistence=%ss",
            timeout,
            query_budget,
            CANCELLATION_BUFFER_SECONDS,
            TIMEOUT_BUFFER_SECONDS,
        )

        try:

            subprocess.run(
                command,
                cwd=PROJECT_ROOT,
                env=runtime_env,
                timeout=timeout,
                check=True,
            )

        except (
            subprocess.CalledProcessError,
            subprocess.TimeoutExpired,
        ):

            logger.exception(
                "Processing stage failed: %s",
                stage,
            )

            try:

                persist_report(
                    manager,
                    stage,
                    output_dir,
                )

            except Exception:
                logger.exception(
                    "Failed to persist diagnostic report."
                )

            raise

        report_uri = persist_report(
            manager,
            stage,
            output_dir,
        )

        filename = STAGES[stage]["report"]

        if filename is not None:

            if report_uri is None:
                raise RuntimeError(
                    f"Expected report missing: {filename}"
                )

            report = manager.read(filename)

            validate_report(
                report,
                filename,
            )

        finished_at = datetime.now(UTC)

        result = {
            "status": "SUCCESS",
            "execution_id": execution_id,
            "stage": stage,
            "report_uri": report_uri,
            "started_at": started_at.isoformat(),
            "finished_at": finished_at.isoformat(),
            "duration_seconds": round(
                (finished_at - started_at).total_seconds(),
                2,
            ),
        }

        logger.info(
            "Completed execution=%s stage=%s",
            execution_id,
            stage,
        )

        return result