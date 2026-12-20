"""Shared configuration for local and AWS Lambda processing."""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]

SQL_ROOT = PROJECT_ROOT / "sql" / "athena"

IS_LAMBDA = bool(os.getenv("AWS_LAMBDA_FUNCTION_NAME"))

DEFAULT_AWS_PROFILE = (
    None
    if IS_LAMBDA
    else "aeriq"
)

DEFAULT_OUTPUT_DIR = (
    Path("/tmp/aeriq/processing")
    if IS_LAMBDA
    else PROJECT_ROOT / "data" / "processing"
)

OUTPUT_DIR = Path(
    os.getenv(
        "AERIQ_OUTPUT_DIR",
        str(DEFAULT_OUTPUT_DIR),
    )
)


def prepare_output_directory() -> Path:
    """Create and return the processing output directory."""

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    return OUTPUT_DIR