import io
import json
from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

from src.api.config import APIConfig
from src.api.dashboard import (
    DASHBOARD_KEY,
    MAX_SNAPSHOT_BYTES,
    DashboardNotReadyError,
    DashboardService,
    InvalidDashboardError,
)


@pytest.fixture
def config():
    return APIConfig(
        environment="dev",
        region="ap-southeast-2",
        dashboard_bucket="test-dashboard",
        data_bucket="test-data",
        state_machine_arn="test-state-machine",
        execution_lock_table="test-lock-table",
        admin_group="aeriq-admins",
    )


@pytest.fixture
def service(config):
    return DashboardService(
        config,
        s3_client=MagicMock(),
    )


@pytest.fixture
def snapshot():
    return {
        "schema_version": "1.0",
        "execution_id": "test-execution",
        "generated_at": "2026-12-20T12:00:00Z",
        "data": {
            "overview": {
                "total_aircraft": 1500,
            }
        },
    }


def mock_snapshot(service, payload):
    if not isinstance(payload, bytes):
        payload = json.dumps(payload).encode("utf-8")

    body = io.BytesIO(payload)

    service.s3.get_object.return_value = {
        "Body": body,
        "ContentLength": len(payload),
    }

    return body


class TestDashboardRetrieval:
    def test_successful_retrieval(self, service, snapshot):
        mock_snapshot(service, snapshot)

        assert service.get_dashboard() == snapshot

    def test_correct_bucket_and_key(self, service, snapshot):
        mock_snapshot(service, snapshot)

        service.get_dashboard()

        service.s3.get_object.assert_called_once_with(
            Bucket="test-dashboard",
            Key=DASHBOARD_KEY,
        )

    def test_body_closed_after_success(self, service, snapshot):
        body = mock_snapshot(service, snapshot)

        service.get_dashboard()

        assert body.closed

    @pytest.mark.parametrize(
        "code",
        ["NoSuchKey", "NotFound", "404"],
    )
    def test_missing_snapshot(self, service, code):
        service.s3.get_object.side_effect = ClientError(
            {"Error": {"Code": code}},
            "GetObject",
        )

        with pytest.raises(DashboardNotReadyError):
            service.get_dashboard()

    def test_access_denied_propagates(self, service):
        service.s3.get_object.side_effect = ClientError(
            {"Error": {"Code": "AccessDenied"}},
            "GetObject",
        )

        with pytest.raises(ClientError):
            service.get_dashboard()


class TestSnapshotValidation:
    @pytest.mark.parametrize(
        "field",
        [
            "schema_version",
            "execution_id",
            "generated_at",
            "data",
        ],
    )
    def test_missing_required_field(
        self, service, snapshot, field
    ):
        del snapshot[field]

        mock_snapshot(service, snapshot)

        with pytest.raises(InvalidDashboardError):
            service.get_dashboard()

    def test_unsupported_schema_version(
        self, service, snapshot
    ):
        snapshot["schema_version"] = "2.0"

        mock_snapshot(service, snapshot)

        with pytest.raises(InvalidDashboardError):
            service.get_dashboard()

    @pytest.mark.parametrize(
        "payload",
        [[], None, "invalid", 123],
    )
    def test_invalid_root_type(self, service, payload):
        mock_snapshot(service, payload)

        with pytest.raises(InvalidDashboardError):
            service.get_dashboard()

    @pytest.mark.parametrize(
        "data",
        [[], None, "invalid", 123],
    )
    def test_invalid_data_type(
        self, service, snapshot, data
    ):
        snapshot["data"] = data

        mock_snapshot(service, snapshot)

        with pytest.raises(InvalidDashboardError):
            service.get_dashboard()

    def test_malformed_json(self, service):
        mock_snapshot(service, b"{invalid json")

        with pytest.raises(InvalidDashboardError):
            service.get_dashboard()

    def test_invalid_encoding(self, service):
        mock_snapshot(service, b"\xff\xfe\xff")

        with pytest.raises(InvalidDashboardError):
            service.get_dashboard()

    def test_empty_snapshot(self, service):
        mock_snapshot(service, b"")

        with pytest.raises(InvalidDashboardError):
            service.get_dashboard()

    def test_empty_data_object(self, service, snapshot):
        snapshot["data"] = {}

        mock_snapshot(service, snapshot)

        assert service.get_dashboard()["data"] == {}


class TestSnapshotSize:
    def test_oversized_content_length(self, service):
        body = io.BytesIO(b"{}")

        service.s3.get_object.return_value = {
            "Body": body,
            "ContentLength": MAX_SNAPSHOT_BYTES + 1,
        }

        with pytest.raises(InvalidDashboardError):
            service.get_dashboard()

        assert body.closed

    def test_oversized_actual_payload(self, service):
        body = io.BytesIO(
            b"x" * (MAX_SNAPSHOT_BYTES + 1)
        )

        service.s3.get_object.return_value = {
            "Body": body,
            "ContentLength": 100,
        }

        with pytest.raises(InvalidDashboardError):
            service.get_dashboard()

        assert body.closed