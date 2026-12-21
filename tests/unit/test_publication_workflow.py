"""Tests for dashboard publication orchestration."""

import json
from pathlib import Path

import pytest


@pytest.fixture
def states():
    path = (
        Path(__file__).resolve().parents[2]
        / "infrastructure"
        / "orchestration"
        / "state_machine.asl.json"
    )

    return json.loads(path.read_text())["States"]


def test_publisher_runs_after_gold_validation(states):
    assert states["ValidateGold"]["Next"] == "PublishDashboard"


def test_publisher_function_arn(states):
    assert (
        states["PublishDashboard"]["Parameters"]["FunctionName"]
        == "${PublisherFunctionArn}"
    )


def test_publisher_receives_execution_id(states):
    payload = states["PublishDashboard"]["Parameters"]["Payload"]

    assert payload["execution_id.$"] == "$.identity.execution_id"


def test_publisher_timeout(states):
    assert states["PublishDashboard"]["TimeoutSeconds"] == 330


def test_publisher_failure_path(states):
    catch = states["PublishDashboard"]["Catch"][0]

    assert catch["ErrorEquals"] == ["States.ALL"]
    assert catch["Next"] == "RecordFailure"


def test_publication_result_preserved(states):
    publisher = states["PublishDashboard"]

    assert publisher["ResultPath"] == "$.publication"
    assert publisher["Next"] == "CheckPublication"


def test_publication_requires_success(states):
    choice = states["CheckPublication"]["Choices"][0]

    assert {
        "Variable": "$.publication.result.status",
        "StringEquals": "VALIDATED",
    } in choice["And"]

    assert choice["Next"] == "RecordSuccess"


def test_publication_requires_matching_execution(states):
    choice = states["CheckPublication"]["Choices"][0]

    assert {
        "Variable": "$.publication.result.execution_id",
        "StringEqualsPath": "$.identity.execution_id",
    } in choice["And"]


def test_unsuccessful_publication_rejected(states):
    assert (
        states["CheckPublication"]["Default"]
        == "PublicationFailed"
    )

    assert (
        states["PublicationFailed"]["Next"]
        == "RecordFailure"
    )


def test_publication_metrics_recorded(states):
    payload = states["RecordSuccess"]["Parameters"]["Payload"]

    assert payload["stage"] == "dashboard_validated"

    assert (
        payload["details"]["publication.$"]
        == "$.publication.result"
    )

    assert (
        payload["details"]["reconciliation.$"]
        == "$.reconciliation.result"
    )


def test_lock_released_after_success(states):
    assert states["RecordSuccess"]["Next"] == "ReleaseLock"

    payload = states["ReleaseLock"]["Parameters"]["Payload"]

    assert payload["safe_to_release"] is True


def test_failure_does_not_release_lock_unsafely(states):
    assert states["RecordFailure"]["Next"] == "PipelineFailed"
    assert states["PipelineFailed"]["Type"] == "Fail"


def test_all_state_transitions_valid(states):
    for state in states.values():
        for key in ("Next", "Default"):
            if key in state:
                assert state[key] in states

        for choice in state.get("Choices", []):
            assert choice["Next"] in states

        for catch in state.get("Catch", []):
            assert catch["Next"] in states


def test_expected_state_count(states):
    assert len(states) == 31


def test_private_validation_mode(states):
    payload = states["PublishDashboard"]["Parameters"]["Payload"]

    assert payload["validate_only"] is True
