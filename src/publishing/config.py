"""Dashboard publisher configuration."""

import os
from dataclasses import dataclass

MAX_SNAPSHOT_BYTES = 4 * 1024 * 1024
SCHEMA_VERSION = "1.0"
LATEST_KEY = "snapshots/latest/dashboard.json"


@dataclass(frozen=True)
class PublisherConfig:
    environment: str
    region: str
    data_bucket: str
    dashboard_bucket: str

    @property
    def database(self) -> str:
        return f"aeriq_{self.environment}_gold"

    @classmethod
    def from_env(cls):
        environment = os.getenv("ENVIRONMENT", "dev")

        if environment != "dev":
            raise ValueError("Unsupported environment")

        return cls(
            environment=environment,
            region=os.getenv("AWS_REGION", "ap-southeast-2"),
            data_bucket=os.environ["DATA_BUCKET"],
            dashboard_bucket=os.environ["DASHBOARD_BUCKET"],
        )
