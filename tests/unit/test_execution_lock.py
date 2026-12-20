"""Unit tests for distributed pipeline execution locking."""

from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

from src.orchestration.execution_lock import ExecutionLock


@pytest.fixture
def lock():

    resource = MagicMock()

    return ExecutionLock(
        table_name="test-execution-locks",
        dynamodb_resource=resource,
    )


def conditional_error():

    return ClientError(
        {
            "Error": {
                "Code": "ConditionalCheckFailedException",
                "Message": "Condition failed",
            },
        },
        "DynamoDBOperation",
    )


def access_denied_error():

    return ClientError(
        {
            "Error": {
                "Code": "AccessDeniedException",
                "Message": "Access denied",
            },
        },
        "DynamoDBOperation",
    )


def test_acquire_lock(lock):

    assert lock.acquire("execution-123") is True

    kwargs = lock.table.put_item.call_args.kwargs

    assert kwargs["Item"]["execution_id"] == "execution-123"

    assert kwargs["Item"]["lock_name"] == "aeriq-pipeline"

    assert kwargs["Item"]["status"] == "LOCKED"

    assert (
        kwargs["ConditionExpression"]
        == "attribute_not_exists(lock_name)"
    )


def test_acquire_existing_lock(lock):
    lock.table.put_item.side_effect = conditional_error()

    lock.table.get_item.return_value = {
        "Item": {
            "execution_id": "execution-123",
        },
    }

    assert lock.acquire("execution-456") is False


def test_acquire_same_owner_retry(lock):
    lock.table.put_item.side_effect = conditional_error()

    lock.table.get_item.return_value = {
        "Item": {
            "execution_id": "execution-123",
        },
    }

    assert lock.acquire("execution-123") is True


def test_acquire_missing_lock_after_conflict(lock):
    lock.table.put_item.side_effect = conditional_error()
    lock.table.get_item.return_value = {}

    assert lock.acquire("execution-123") is False


def test_acquire_access_denied(lock):

    lock.table.put_item.side_effect = access_denied_error()

    with pytest.raises(ClientError):
        lock.acquire("execution-123")


def test_release_owned_lock(lock):

    assert lock.release("execution-123") is True

    kwargs = lock.table.delete_item.call_args.kwargs

    assert kwargs["ConditionExpression"] == (
        "execution_id = :execution_id"
    )

    assert kwargs["ExpressionAttributeValues"] == {
        ":execution_id": "execution-123",
    }


def test_release_unowned_lock(lock):

    lock.table.delete_item.side_effect = conditional_error()

    assert lock.release("execution-456") is False


def test_release_access_denied(lock):

    lock.table.delete_item.side_effect = access_denied_error()

    with pytest.raises(ClientError):
        lock.release("execution-123")


def test_get_existing_lock(lock):

    item = {
        "lock_name": "aeriq-pipeline",
        "execution_id": "execution-123",
        "status": "LOCKED",
    }

    lock.table.get_item.return_value = {
        "Item": item,
    }

    assert lock.get_lock() == item

    lock.table.get_item.assert_called_once_with(
        Key={
            "lock_name": "aeriq-pipeline",
        },
        ConsistentRead=True,
    )


def test_get_missing_lock(lock):

    lock.table.get_item.return_value = {}

    assert lock.get_lock() is None


def test_is_locked(lock):

    lock.table.get_item.return_value = {
        "Item": {
            "execution_id": "execution-123",
        },
    }

    assert lock.is_locked() is True


def test_is_not_locked(lock):

    lock.table.get_item.return_value = {}

    assert lock.is_locked() is False


def test_correct_owner(lock):

    lock.table.get_item.return_value = {
        "Item": {
            "execution_id": "execution-123",
        },
    }

    assert lock.is_owner("execution-123") is True


def test_incorrect_owner(lock):

    lock.table.get_item.return_value = {
        "Item": {
            "execution_id": "execution-123",
        },
    }

    assert lock.is_owner("execution-456") is False


def test_owner_without_lock(lock):

    lock.table.get_item.return_value = {}

    assert lock.is_owner("execution-123") is False


@pytest.mark.parametrize(
    "execution_id",
    ["", " ", None, 123],
)
def test_invalid_execution_id(lock, execution_id):

    with pytest.raises(ValueError):
        lock.acquire(execution_id)

    with pytest.raises(ValueError):
        lock.release(execution_id)

    with pytest.raises(ValueError):
        lock.is_owner(execution_id)

    lock.table.put_item.assert_not_called()
    lock.table.delete_item.assert_not_called()
    lock.table.get_item.assert_not_called()