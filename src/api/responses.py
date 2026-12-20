import json
from typing import Any


def response(
    status_code: int,
    body: dict[str, Any],
) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
        "body": json.dumps(
            body,
            allow_nan=False,
            separators=(",", ":"),
        ),
        "isBase64Encoded": False,
    }


def success(
    data: dict[str, Any],
    status_code: int = 200,
) -> dict[str, Any]:
    return response(
        status_code,
        {
            "success": True,
            "data": data,
        },
    )


def error(
    status_code: int,
    code: str,
    message: str,
) -> dict[str, Any]:
    return response(
        status_code,
        {
            "success": False,
            "error": {
                "code": code,
                "message": message,
            },
        },
    )