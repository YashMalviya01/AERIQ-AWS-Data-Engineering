import argparse
import json
import logging
import time

import boto3

logger = logging.getLogger(__name__)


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
        session = boto3.Session(
            profile_name=profile,
            region_name=region,
        )

        self.client = session.client("athena")
        self.account_id = session.client(
            "sts"
        ).get_caller_identity()["Account"]

        self.bucket = bucket
        self.environment = environment
        self.workgroup = f"aeriq-{environment}-analytics"
        self.output_location = (
            f"s3://{bucket}/athena-results/"
        )

        self.poll_interval = poll_interval
        self.timeout = timeout

    def execute(self, sql, database=None):

        database = (
            database
            or f"aeriq_{self.environment}_bronze"
        )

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

        logger.info("Athena query started: %s", query_id)

        started = time.monotonic()

        while True:

            response = self.client.get_query_execution(
                QueryExecutionId=query_id
            )

            execution = response["QueryExecution"]
            status = execution["Status"]
            state = status["State"]

            if state == "SUCCEEDED":

                statistics = execution.get(
                    "Statistics", {}
                )

                result = {
                    "query_id": query_id,
                    "status": state,
                    "database": database,
                    "workgroup": self.workgroup,
                    "bytes_scanned": statistics.get(
                        "DataScannedInBytes", 0
                    ),
                    "engine_execution_ms": statistics.get(
                        "EngineExecutionTimeInMillis", 0
                    ),
                    "total_execution_ms": statistics.get(
                        "TotalExecutionTimeInMillis", 0
                    ),
                    "output_location": execution.get(
                        "ResultConfiguration", {}
                    ).get("OutputLocation"),
                }

                logger.info(
                    "Athena query succeeded: %s",
                    json.dumps(result),
                )

                return result

            if state in {"FAILED", "CANCELLED"}:
                reason = status.get(
                    "StateChangeReason",
                    "Unknown error",
                )

                raise RuntimeError(
                    f"Athena query {query_id} "
                    f"{state}: {reason}"
                )

            if time.monotonic() - started > self.timeout:

                self.client.stop_query_execution(
                    QueryExecutionId=query_id
                )

                raise TimeoutError(
                    f"Athena query timed out: {query_id}"
                )

            time.sleep(self.poll_interval)

    def fetch_results(self, query_id):

        paginator = self.client.get_paginator(
            "get_query_results"
        )

        columns = []
        rows = []
        first_page = True

        for page in paginator.paginate(
            QueryExecutionId=query_id
        ):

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

        execution = self.execute(sql, database)

        execution["rows"] = self.fetch_results(
            execution["query_id"]
        )

        return execution


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--DATA_BUCKET", required=True)
    parser.add_argument("--PROFILE", default=None)
    parser.add_argument(
        "--REGION", default="ap-southeast-2"
    )
    parser.add_argument("--ENVIRONMENT", default="dev")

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