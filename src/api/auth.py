import json
from typing import Any


class AuthenticationError(Exception):
    pass


class AuthorizationError(Exception):
    pass


def get_claims(event: dict[str, Any]) -> dict[str, Any]:
    claims = (
        event.get("requestContext", {})
        .get("authorizer", {})
        .get("jwt", {})
        .get("claims", {})
    )

    if not isinstance(claims, dict) or not claims.get("sub"):
        raise AuthenticationError("Authentication required.")

    if claims.get("token_use") != "access":
        raise AuthenticationError(
            "A valid access token is required."
        )

    return claims


def get_groups(claims: dict[str, Any]) -> set[str]:
    groups = claims.get("cognito:groups", [])

    if isinstance(groups, list):
        return {
            group
            for group in groups
            if isinstance(group, str)
        }

    if isinstance(groups, str):
        try:
            parsed = json.loads(groups)
        except json.JSONDecodeError:
            parsed = None

        if isinstance(parsed, list):
            return {
                group
                for group in parsed
                if isinstance(group, str)
            }

        return {
            group.strip()
            for group in groups.strip("[]").split(",")
            if group.strip()
        }

    return set()


def require_admin(
    event: dict[str, Any],
    admin_group: str = "aeriq-admins",
) -> dict[str, Any]:
    claims = get_claims(event)

    if admin_group not in get_groups(claims):
        raise AuthorizationError(
            "Administrator access required."
        )

    return claims