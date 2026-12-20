"""Athena query execution with runtime deadline protection."""

import argparse
import json
import logging
import time

import boto3
from botocore.config import Config

from src.processing.runtime.deadline import (
    ensure_time_available,
    get_execution_deadline,
    get_query_deadline,
    remaining_seconds,
)

logger = logging.getLogger(__name__)

AWS_CLIENT_CONFIG = Config(
    connect_timeout=3,
    read_timeout=5,
    retries={
        "mode": "standard",
        "total_max_attempts": 2,
    },
)


class AthenaQueryExecutor:

    def __init__(
        self,
        bucket,
        profile=None,
        region="ap-southeast-2",
        environment="dev",
        poll_interval=2,
        timeout=300,
    ):

        if poll_interval <= 0:
            raise ValueError(
                "Polling interval must be positive."
            )

        execution_deadline = get_execution_deadline()

        if execution_deadline is not None:
            ensure_time_available(execution_deadline)

        session = boto3.Session(
            profile_name=profile,
            region_name=region,
        )

        self.client = session.client(
            "athena",
            config=AWS_CLIENT_CONFIG,
        )

        self.account_id = session.client(
            "sts",
            config=AWS_CLIENT_CONFIG,
        ).get_caller_identity()["Account"]

        self.bucket = bucket
        self.environment = environment
        self.workgroup = f"aeriq-{environment}-analytics"

        self.output_location = (
            f"s3://{bucket}/athena-results/"
        )

        self.poll_interval = poll_interval
        self.timeout = timeout

    def cancel_query(self, query_id):
        """Request cancellation of a remote Athena query."""

        try:

            self.client.stop_query_execution(
                QueryExecutionId=query_id,
            )

            logger.warning(
                "Athena cancellation requested: %s",
                query_id,
            )

            return True

        except Exception:

            logger.exception(
                "Athena cancellation failed: %s",
                query_id,
            )

            return False

    def execute(self, sql, database=None):
        """Execute an Athena query within its deadline."""

        database = (
            database
            or f"aeriq_{self.environment}_bronze"
        )

        deadline = get_query_deadline(self.timeout)

        ensure_time_available(deadline)

        query_id = None
        terminal_state = False

        try:

            response = self.client.start_query_execution(
                QueryString=sql,
                QueryExecutionContext={
                    "Catalog": "AwsDataCatalog",
                    "Database": database,
                },
                ResultConfiguration={
                    "OutputLocation": self.output_location,
                    "ExpectedBucketOwner": self.account_id,
                    "EncryptionConfiguration": {
                        "EncryptionOption": "SSE_S3",
                    },
                },
                WorkGroup=self.workgroup,
            )

            query_id = response["QueryExecutionId"]

            logger.info(
                "Athena query started: %s",
                query_id,
            )

            while True:

                ensure_time_available(deadline)

                response = self.client.get_query_execution(
                    QueryExecutionId=query_id,
                )

                execution = response["QueryExecution"]
                status = execution["Status"]
                state = status["State"]

                if state == "SUCCEEDED":

                    terminal_state = True

                    statistics = execution.get(
                        "Statistics",
                        {},
                    )

                    result = {
                        "query_id": query_id,
                        "status": state,
                        "database": database,
                        "workgroup": self.workgroup,
                        "bytes_scanned": statistics.get(
                            "DataScannedInBytes",
                            0,
                        ),
                        "engine_execution_ms": statistics.get(
                            "EngineExecutionTimeInMillis",
                            0,
                        ),
                        "total_execution_ms": statistics.get(
                            "TotalExecutionTimeInMillis",
                            0,
                        ),
                        "output_location": execution.get(
                            "ResultConfiguration",
                            {},
                        ).get("OutputLocation"),
                    }

                    ensure_time_available(deadline)

                    logger.info(
                        "Athena query succeeded: %s",
                        json.dumps(result),
                    )

                    return result

                if state in {"FAILED", "CANCELLED"}:

                    terminal_state = True

                    reason = status.get(
                        "StateChangeReason",
                        "Unknown error",
                    )

                    raise RuntimeError(
                        f"Athena query {query_id} "
                        f"{state}: {reason}"
                    )

                ensure_time_available(deadline)

                sleep_seconds = min(
                    self.poll_interval,
                    remaining_seconds(deadline),
                )

                time.sleep(sleep_seconds)

        except TimeoutError:

            if query_id is not None and not terminal_state:
                self.cancel_query(query_id)

            logger.exception(
                "Athena execution deadline exceeded: %s",
                query_id,
            )

            raise

        except Exception:

            if query_id is not None and not terminal_state:
                self.cancel_query(query_id)

            logger.exception(
                "Athena execution failed: %s",
                query_id,
            )

            raise

    def fetch_results(self, query_id):
        """Retrieve Athena results within the runtime budget."""

        deadline = get_query_deadline(self.timeout)

        ensure_time_available(deadline)

        paginator = self.client.get_paginator(
            "get_query_results"
        )

        columns = []
        rows = []
        first_page = True

        pages = iter(
            paginator.paginate(
                QueryExecutionId=query_id,
            )
        )

        while True:

            ensure_time_available(deadline)

            try:
                page = next(pages)
            except StopIteration:
                break

            ensure_time_available(deadline)

            result_set = page["ResultSet"]

            if first_page:

                columns = [
                    column["Name"]
                    for column in result_set[
                        "ResultSetMetadata"
                    ]["ColumnInfo"]
                ]

            page_rows = result_set["Rows"]

            if first_page:

                page_rows = page_rows[1:]
                first_page = False

            for row in page_rows:

                values = [
                    value.get("VarCharValue")
                    for value in row["Data"]
                ]

                rows.append(
                    dict(zip(columns, values))
                )

        return rows

    def query(self, sql, database=None):
        """Execute a query and retrieve its result rows."""

        execution = self.execute(
            sql,
            database,
        )

        execution["rows"] = self.fetch_results(
            execution["query_id"]
        )

        return execution


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--DATA_BUCKET", required=True)
    parser.add_argument("--PROFILE", default=None)

    parser.add_argument(
        "--REGION",
        default="ap-southeast-2",
    )

    parser.add_argument(
        "--ENVIRONMENT",
        default="dev",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    executor = AthenaQueryExecutor(
        bucket=args.DATA_BUCKET,
        profile=args.PROFILE,
        region=args.REGION,
        environment=args.ENVIRONMENT,
    )

    result = executor.query(
        """
        SELECT
            'AERIQ' AS project,
            'Athena Engine 3' AS processing_engine,
            current_timestamp AS executed_at,
            1 AS connection_status
        """
    )

    print(json.dumps(result, indent=4))


if __name__ == "__main__":
    main()