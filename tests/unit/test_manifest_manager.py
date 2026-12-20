"""Unit tests for S3 execution manifests."""

import io
import json
from unittest.mock import MagicMock

import pytest

from src.processing.runtime.manifest import ManifestManager


@pytest.fixture
def s3():
    return MagicMock()


@pytest.fixture
def manager(s3):
    return ManifestManager(
        bucket="aeriq-test-bucket",
        execution_id="test-run-001",
        s3_client=s3,
    )


def test_manifest_key(manager):
    assert manager.key("execution.json") == (
        "manifests/pipeline/"
        "execution_id=test-run-001/"
        "execution.json"
    )


@pytest.mark.parametrize(
    "execution_id",
    ["", "../invalid", "run/123", "a" * 81],
)
def test_invalid_execution_id(s3, execution_id):
    with pytest.raises(ValueError):
        ManifestManager(
            bucket="test-bucket",
            execution_id=execution_id,
            s3_client=s3,
        )


def test_invalid_filename(manager):
    with pytest.raises(ValueError):
        manager.key("../credentials.json")


def test_write_manifest(manager, s3):
    uri = manager.write(
        "execution.json",
        {"status": "RUNNING"},
    )

    assert uri.startswith("s3://aeriq-test-bucket/")

    kwargs = s3.put_object.call_args.kwargs

    assert kwargs["ServerSideEncryption"] == "AES256"

    assert kwargs["Metadata"] == {
        "execution-id": "test-run-001"
    }

    assert json.loads(kwargs["Body"]) == {
        "status": "RUNNING"
    }


def test_read_manifest(manager, s3):
    s3.get_object.return_value = {
        "Body": io.BytesIO(
            b'{"status": "SUCCESS"}'
        ),
        "Metadata": {
            "execution-id": "test-run-001"
        },
    }

    report = manager.read("execution.json")

    assert report["status"] == "SUCCESS"


def test_execution_mismatch(manager, s3):
    s3.get_object.return_value = {
        "Body": io.BytesIO(b"{}"),
        "Metadata": {
            "execution-id": "another-run"
        },
    }

    with pytest.raises(ValueError):
        manager.read("execution.json")


def test_upload_file(manager, s3, tmp_path):
    path = tmp_path / "execution.json"

    path.write_text(
        json.dumps({"status": "SUCCESS"})
    )

    manager.upload_file(path)

    s3.put_object.assert_called_once()


def test_download_file(manager, s3, tmp_path):
    s3.get_object.return_value = {
        "Body": io.BytesIO(
            b'{"status": "SUCCESS"}'
        ),
        "Metadata": {
            "execution-id": "test-run-001"
        },
    }

    path = manager.download_file(
        "execution.json",
        tmp_path,
    )

    assert path.exists()

    assert json.loads(path.read_text()) == {
        "status": "SUCCESS"
    }


def test_execution_isolation(s3):
    first = ManifestManager(
        "test-bucket",
        "run-001",
        s3,
    )

    second = ManifestManager(
        "test-bucket",
        "run-002",
        s3,
    )

    assert first.key("execution.json") != second.key(
        "execution.json"
    )