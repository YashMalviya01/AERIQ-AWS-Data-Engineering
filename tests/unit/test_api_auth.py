import pytest

from src.api.auth import (
    AuthenticationError,
    AuthorizationError,
    get_claims,
    get_groups,
    require_admin,
)


def make_event(claims):
    return {
        "requestContext": {
            "authorizer": {
                "jwt": {
                    "claims": claims,
                }
            }
        }
    }


def make_claims(**overrides):
    claims = {
        "sub": "test-admin-user",
        "token_use": "access",
        "cognito:groups": ["aeriq-admins"],
    }

    claims.update(overrides)

    return claims


class TestGetClaims:
    def test_valid_access_token(self):
        claims = make_claims()

        assert get_claims(make_event(claims)) == claims

    def test_missing_authorizer(self):
        with pytest.raises(AuthenticationError):
            get_claims({})

    def test_empty_claims(self):
        with pytest.raises(AuthenticationError):
            get_claims(make_event({}))

    def test_missing_subject(self):
        claims = make_claims()
        del claims["sub"]

        with pytest.raises(AuthenticationError):
            get_claims(make_event(claims))

    def test_empty_subject(self):
        with pytest.raises(AuthenticationError):
            get_claims(make_event(make_claims(sub="")))

    def test_reject_id_token(self):
        claims = make_claims(token_use="id")

        with pytest.raises(AuthenticationError):
            get_claims(make_event(claims))

    def test_missing_token_type(self):
        claims = make_claims()
        del claims["token_use"]

        with pytest.raises(AuthenticationError):
            get_claims(make_event(claims))

    def test_invalid_claims_type(self):
        with pytest.raises(AuthenticationError):
            get_claims(make_event("invalid"))


class TestGetGroups:
    @pytest.mark.parametrize(
        ("groups", "expected"),
        [
            (
                ["aeriq-admins"],
                {"aeriq-admins"},
            ),
            (
                ["aeriq-admins", "viewers"],
                {"aeriq-admins", "viewers"},
            ),
            (
                '["aeriq-admins", "viewers"]',
                {"aeriq-admins", "viewers"},
            ),
            (
                "[aeriq-admins, viewers]",
                {"aeriq-admins", "viewers"},
            ),
            (
                "aeriq-admins",
                {"aeriq-admins"},
            ),
            (
                "aeriq-admins, viewers",
                {"aeriq-admins", "viewers"},
            ),
            ([], set()),
            ("", set()),
            (None, set()),
            (123, set()),
            (
                ["aeriq-admins", 123, None],
                {"aeriq-admins"},
            ),
            (
                '["aeriq-admins", 123, null]',
                {"aeriq-admins"},
            ),
        ],
    )
    def test_group_formats(self, groups, expected):
        claims = {"cognito:groups": groups}

        assert get_groups(claims) == expected

    def test_missing_groups(self):
        assert get_groups({}) == set()


class TestRequireAdmin:
    def test_valid_administrator(self):
        claims = make_claims()

        assert require_admin(make_event(claims)) == claims

    def test_non_administrator(self):
        claims = make_claims(
            **{"cognito:groups": ["viewers"]}
        )

        with pytest.raises(AuthorizationError):
            require_admin(make_event(claims))

    def test_missing_groups(self):
        claims = make_claims()
        del claims["cognito:groups"]

        with pytest.raises(AuthorizationError):
            require_admin(make_event(claims))

    def test_unauthenticated_request(self):
        with pytest.raises(AuthenticationError):
            require_admin({})

    def test_admin_with_id_token(self):
        claims = make_claims(token_use="id")

        with pytest.raises(AuthenticationError):
            require_admin(make_event(claims))

    def test_similar_group_name_rejected(self):
        claims = make_claims(
            **{"cognito:groups": ["aeriq-admins-fake"]}
        )

        with pytest.raises(AuthorizationError):
            require_admin(make_event(claims))

    def test_custom_admin_group(self):
        claims = make_claims(
            **{"cognito:groups": ["custom-admins"]}
        )

        assert require_admin(
            make_event(claims),
            admin_group="custom-admins",
        ) == claims

    def test_group_case_sensitivity(self):
        claims = make_claims(
            **{"cognito:groups": ["AERIQ-ADMINS"]}
        )

        with pytest.raises(AuthorizationError):
            require_admin(make_event(claims))