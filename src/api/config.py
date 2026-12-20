import os
from dataclasses import dataclass


@dataclass(frozen=True)
class APIConfig:
    environment: str
    region: str
    dashboard_bucket: str
    data_bucket: str
    state_machine_arn: str
    execution_lock_table: str
    admin_group: str

    @classmethod
    def from_env(cls) -> "APIConfig":
        return cls(
            environment=os.getenv("ENVIRONMENT", "dev"),
            region=os.getenv("AWS_REGION", "ap-southeast-2"),
            dashboard_bucket=os.environ["DASHBOARD_BUCKET"],
            data_bucket=os.environ["DATA_BUCKET"],
            state_machine_arn=os.environ["STATE_MACHINE_ARN"],
            execution_lock_table=os.environ[
                "EXECUTION_LOCK_TABLE_NAME"
            ],
            admin_group=os.getenv(
                "ADMIN_GROUP", "aeriq-admins"
            ),
        )