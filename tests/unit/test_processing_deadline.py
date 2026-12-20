"""Unit tests for processing execution deadlines."""

import pytest

from src.processing.runtime import deadline


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):

    monkeypatch.delenv(
        deadline.DEADLINE_ENV_VAR,
        raising=False,
    )

    monkeypatch.setattr(
        deadline.time,
        "monotonic",
        lambda: 100.0,
    )


def test_no_execution_deadline():

    assert deadline.get_execution_deadline() is None


def test_execution_deadline(monkeypatch):

    monkeypatch.setenv(
        deadline.DEADLINE_ENV_VAR,
        "500",
    )

    assert deadline.get_execution_deadline() == 500.0


@pytest.mark.parametrize(
    "value",
    ["invalid", "nan", "inf", "-inf"],
)
def test_invalid_execution_deadline(monkeypatch, value):

    monkeypatch.setenv(
        deadline.DEADLINE_ENV_VAR,
        value,
    )

    with pytest.raises(ValueError):
        deadline.get_execution_deadline()


def test_default_query_deadline():

    assert deadline.get_query_deadline(300) == 400.0


def test_execution_deadline_takes_priority(monkeypatch):

    monkeypatch.setenv(
        deadline.DEADLINE_ENV_VAR,
        "200",
    )

    assert deadline.get_query_deadline(300) == 200.0


def test_query_deadline_takes_priority(monkeypatch):

    monkeypatch.setenv(
        deadline.DEADLINE_ENV_VAR,
        "900",
    )

    assert deadline.get_query_deadline(300) == 400.0


@pytest.mark.parametrize(
    "timeout",
    [0, -1, float("inf"), float("nan")],
)
def test_invalid_query_timeout(timeout):

    with pytest.raises(ValueError):
        deadline.get_query_deadline(timeout)


def test_remaining_seconds():

    assert deadline.remaining_seconds(150) == 50.0


def test_expired_remaining_seconds():

    assert deadline.remaining_seconds(90) == 0.0


def test_time_available():

    deadline.ensure_time_available(150)


def test_deadline_exceeded():

    with pytest.raises(TimeoutError):
        deadline.ensure_time_available(100)