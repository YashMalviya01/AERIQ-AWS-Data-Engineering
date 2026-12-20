"""Unit tests for the processing Lambda runtime."""

import json
import subprocess
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from src.processing.runtime import handler
from src.processing.runtime.deadline import DEADLINE_ENV_VAR


@pytest.fixture
def context():

    context = MagicMock()

    context.get_remaining_time_in_millis.return_value = (
        900000
    )

    return context


@pytest.fixture
def runtime(monkeypatch):

    monkeypatch.setenv("DATA_BUCKET", "test-bucket")
    monkeypatch.setenv("AWS_REGION", "ap-southeast-2")
    monkeypatch.setenv("ENVIRONMENT", "dev")

    manager = MagicMock()

    monkeypatch.setattr(
        handler,
        "ManifestManager",
        lambda **kwargs: manager,
    )

    runner = MagicMock()

    monkeypatch.setattr(
        handler.subprocess,
        "run",
        runner,
    )

    return manager, runner


def test_stage_count():

    assert len(handler.STAGES) == 8


def test_valid_event():

    result = handler.validate_event({
        "execution_id": "execution-123",
        "stage": "silver_etl",
    })

    assert result == (
        "execution-123",
        "silver_etl",
    )


def test_invalid_event_type():

    with pytest.raises(TypeError):
        handler.validate_event("invalid")


@pytest.mark.parametrize(
    "event",
    [
        {},
        {"stage": "silver_etl"},
        {
            "execution_id": "execution-123",
            "stage": "unknown",
        },
        {
            "execution_id": "",
            "stage": "silver_etl",
        },
    ],
)
def test_invalid_event(event):

    with pytest.raises(ValueError):
        handler.validate_event(event)


@pytest.mark.parametrize(
    "stage",
    list(handler.STAGES),
)
def test_command_configuration(stage):

    command = handler.build_command(
        stage,
        "test-bucket",
        "ap-southeast-2",
        "dev",
    )

    assert "--DATA_BUCKET" in command
    assert "--REGION" in command
    assert "--VERIFY_BASELINE" not in command
    assert "--PROFILE" not in command

    assert (
        "--ENVIRONMENT" in command
    ) == handler.STAGES[stage]["environment_argument"]

    assert (
        "--PUBLISH" in command
    ) == handler.STAGES[stage]["publish"]


def test_runtime_environment(tmp_path, monkeypatch):

    monkeypatch.setenv("AWS_PROFILE", "aeriq")
    monkeypatch.setenv("AWS_DEFAULT_PROFILE", "aeriq")
    monkeypatch.setenv(DEADLINE_ENV_VAR, "123")

    environment = handler.build_runtime_environment(
        tmp_path,
    )

    assert environment["AERIQ_OUTPUT_DIR"] == str(tmp_path)

    assert "AWS_PROFILE" not in environment
    assert "AWS_DEFAULT_PROFILE" not in environment
    assert DEADLINE_ENV_VAR not in environment


def test_remaining_timeout(context):

    assert handler.remaining_timeout(context) == 840


def test_insufficient_timeout(context):

    context.get_remaining_time_in_millis.return_value = (
        30000
    )

    with pytest.raises(TimeoutError):
        handler.remaining_timeout(context)


def test_successful_report():

    handler.validate_report(
        {"status": "SUCCESS"},
        "athena_silver_metrics.json",
    )


def test_failed_report():

    with pytest.raises(RuntimeError):
        handler.validate_report(
            {"status": "FAILED"},
            "athena_silver_metrics.json",
        )


def test_successful_publication():

    handler.validate_report(
        {
            "status": "SUCCESS",
            "publication_status": "SUCCESS",
            "checks_failed": 0,
        },
        "athena_gold_validation.json",
    )


@pytest.mark.parametrize(
    "report",
    [
        {
            "status": "SUCCESS",
            "publication_status": "FAILED",
            "checks_failed": 0,
        },
        {
            "status": "SUCCESS",
            "publication_status": "SUCCESS",
            "checks_failed": 1,
        },
    ],
)
def test_failed_publication(report):

    with pytest.raises(RuntimeError):
        handler.validate_report(
            report,
            "athena_gold_validation.json",
        )


def test_restore_dependencies(tmp_path):

    manager = MagicMock()

    manager.read.return_value = {
        "status": "SUCCESS",
    }

    handler.restore_dependencies(
        manager,
        "silver_etl",
        tmp_path,
    )

    manager.download_file.assert_called_once_with(
        "athena_silver_sql_test.json",
        tmp_path,
    )


def test_failed_dependency(tmp_path):

    manager = MagicMock()

    manager.read.return_value = {
        "status": "FAILED",
    }

    with pytest.raises(RuntimeError):
        handler.restore_dependencies(
            manager,
            "silver_etl",
            tmp_path,
        )

    manager.download_file.assert_not_called()


def test_persist_report(tmp_path):

    manager = MagicMock()

    path = tmp_path / "athena_silver_metrics.json"

    path.write_text(
        json.dumps({"status": "SUCCESS"}),
    )

    handler.persist_report(
        manager,
        "silver_etl",
        tmp_path,
    )

    manager.upload_file.assert_called_once_with(path)


def test_missing_report(tmp_path):

    manager = MagicMock()

    result = handler.persist_report(
        manager,
        "silver_etl",
        tmp_path,
    )

    assert result is None

    manager.upload_file.assert_not_called()


def test_successful_stage_without_report(runtime, context):

    manager, runner = runtime

    result = handler.lambda_handler(
        {
            "execution_id": "execution-123",
            "stage": "normalize_bronze",
        },
        context,
    )

    assert result["status"] == "SUCCESS"
    assert result["report_uri"] is None

    runner.assert_called_once()

    kwargs = runner.call_args.kwargs

    assert kwargs["timeout"] == 840
    assert DEADLINE_ENV_VAR in kwargs["env"]

    manager.upload_file.assert_not_called()


def test_successful_stage_with_report(runtime, context):

    manager, runner = runtime

    manager.read.return_value = {
        "status": "SUCCESS",
    }

    manager.upload_file.return_value = (
        "s3://test-bucket/manifest.json"
    )

    def create_report(*args, **kwargs):

        output_dir = Path(
            kwargs["env"]["AERIQ_OUTPUT_DIR"],
        )

        path = (
            output_dir
            / "athena_bronze_validation.json"
        )

        path.write_text(
            json.dumps({"status": "SUCCESS"}),
        )

    runner.side_effect = create_report

    result = handler.lambda_handler(
        {
            "execution_id": "execution-123",
            "stage": "validate_bronze",
        },
        context,
    )

    assert result["status"] == "SUCCESS"
    assert result["report_uri"] is not None

    manager.upload_file.assert_called_once()


def test_missing_expected_report(runtime, context):

    with pytest.raises(
        RuntimeError,
        match="Expected report missing",
    ):
        handler.lambda_handler(
            {
                "execution_id": "execution-123",
                "stage": "validate_bronze",
            },
            context,
        )


def test_subprocess_failure(runtime, context):

    _, runner = runtime

    runner.side_effect = subprocess.CalledProcessError(
        1,
        ["python"],
    )

    with pytest.raises(subprocess.CalledProcessError):
        handler.lambda_handler(
            {
                "execution_id": "execution-123",
                "stage": "normalize_bronze",
            },
            context,
        )


def test_subprocess_timeout(runtime, context):

    _, runner = runtime

    runner.side_effect = subprocess.TimeoutExpired(
        ["python"],
        840,
    )

    with pytest.raises(subprocess.TimeoutExpired):
        handler.lambda_handler(
            {
                "execution_id": "execution-123",
                "stage": "normalize_bronze",
            },
            context,
        )


def test_insufficient_processing_budget(runtime, context):

    _, runner = runtime

    context.get_remaining_time_in_millis.return_value = (
        80000
    )

    with pytest.raises(TimeoutError):
        handler.lambda_handler(
            {
                "execution_id": "execution-123",
                "stage": "normalize_bronze",
            },
            context,
        )

    runner.assert_not_called()