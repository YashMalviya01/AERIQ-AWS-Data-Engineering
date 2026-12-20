"""Execution-specific S3 manifest management for AERIQ."""

import json
import re
from pathlib import Path

import boto3

REPORT_NAMES = frozenset({
    "execution.json",
    "athena_bronze_validation.json",
    "athena_silver_sql_test.json",
    "athena_silver_metrics.json",
    "athena_silver_validation.json",
    "athena_gold_metrics.json",
    "athena_gold_validation.json",
})


class ManifestManager:
    """Persist and retrieve execution-specific reports."""

    def __init__(
        self,
        bucket: str,
        execution_id: str,
        s3_client=None,
    ):
        if not re.fullmatch(
            r"[A-Za-z0-9_-]{1,80}",
            execution_id,
        ):
            raise ValueError("Invalid execution ID")

        self.bucket = bucket
        self.execution_id = execution_id

        self.s3 = (
            s3_client
            if s3_client is not None
            else boto3.client("s3")
        )

        self.prefix = (
            "manifests/pipeline/"
            f"execution_id={execution_id}/"
        )

    def key(self, filename: str) -> str:
        """Return a validated execution-specific S3 key."""

        if filename not in REPORT_NAMES:
            raise ValueError(
                f"Unsupported report: {filename}"
            )

        return f"{self.prefix}{filename}"

    def write(
        self,
        filename: str,
        report: dict,
    ) -> str:
        """Persist a JSON report to S3."""

        key = self.key(filename)

        self.s3.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=json.dumps(
                report,
                indent=4,
                allow_nan=False,
            ).encode("utf-8"),
            ContentType="application/json",
            ServerSideEncryption="AES256",
            Metadata={
                "execution-id": self.execution_id,
            },
        )

        return f"s3://{self.bucket}/{key}"

    def read(self, filename: str) -> dict:
        """Retrieve a JSON report from S3."""

        response = self.s3.get_object(
            Bucket=self.bucket,
            Key=self.key(filename),
        )

        metadata = response.get("Metadata", {})

        if metadata.get("execution-id") != self.execution_id:
            response["Body"].close()
            raise ValueError(
                "Manifest execution ID mismatch"
            )

        body = response["Body"]

        try:
            report = json.loads(body.read())
        finally:
            body.close()

        if not isinstance(report, dict):
            raise TypeError(
                "Manifest must contain a JSON object"
            )

        return report

    def upload_file(self, path: Path) -> str:
        """Upload a locally generated JSON report."""

        path = Path(path)

        report = json.loads(path.read_text())

        if not isinstance(report, dict):
            raise TypeError(
                "Report must contain a JSON object"
            )

        return self.write(path.name, report)

    def download_file(
        self,
        filename: str,
        output_dir: Path,
    ) -> Path:
        """Restore an execution report to local storage."""

        report = self.read(filename)

        output_dir = Path(output_dir)
        output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        path = output_dir / filename

        path.write_text(
            json.dumps(report, indent=4)
        )

        return path