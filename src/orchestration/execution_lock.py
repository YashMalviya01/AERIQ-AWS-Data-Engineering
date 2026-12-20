"""Distributed pipeline execution locking using DynamoDB."""

from datetime import UTC, datetime

import boto3
from botocore.exceptions import ClientError


class ExecutionLock:

    LOCK_NAME = "aeriq-pipeline"

    def __init__(
        self,
        table_name: str,
        dynamodb_resource=None,
    ):
        resource = (
            dynamodb_resource
            if dynamodb_resource is not None
            else boto3.resource("dynamodb")
        )

        self.table = resource.Table(table_name)

    @staticmethod
    def validate_execution_id(execution_id: str):
        """Validate the execution owner identifier."""

        if (
            not isinstance(execution_id, str)
            or not execution_id.strip()
        ):
            raise ValueError(
                "A valid execution ID is required."
            )

    def acquire(self, execution_id: str) -> bool:
        """Acquire the lock or confirm existing ownership."""

        self.validate_execution_id(execution_id)

        try:
            self.table.put_item(
                Item={
                    "lock_name": self.LOCK_NAME,
                    "execution_id": execution_id,
                    "acquired_at": datetime.now(
                        UTC
                    ).isoformat(),
                    "status": "LOCKED",
                },
                ConditionExpression=(
                    "attribute_not_exists(lock_name)"
                ),
            )

            return True

        except ClientError as exc:
            if (
                exc.response["Error"]["Code"]
                == "ConditionalCheckFailedException"
            ):
                return self.is_owner(execution_id)

            raise

    def release(self, execution_id: str) -> bool:
        """Release the lock only if the caller owns it."""

        self.validate_execution_id(execution_id)

        try:
            self.table.delete_item(
                Key={
                    "lock_name": self.LOCK_NAME,
                },
                ConditionExpression=(
                    "execution_id = :execution_id"
                ),
                ExpressionAttributeValues={
                    ":execution_id": execution_id,
                },
            )

            return True

        except ClientError as exc:
            if (
                exc.response["Error"]["Code"]
                == "ConditionalCheckFailedException"
            ):
                return False

            raise

    def get_lock(self) -> dict | None:
        """Retrieve the current lock using a consistent read."""

        response = self.table.get_item(
            Key={
                "lock_name": self.LOCK_NAME,
            },
            ConsistentRead=True,
        )

        return response.get("Item")

    def is_locked(self) -> bool:
        """Check whether a pipeline lock exists."""

        return self.get_lock() is not None

    def is_owner(self, execution_id: str) -> bool:
        """Check whether an execution owns the current lock."""

        self.validate_execution_id(execution_id)

        lock = self.get_lock()

        return (
            lock is not None
            and lock.get("execution_id") == execution_id
        )