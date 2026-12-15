"""End-to-end authentication scenarios, focused on the security properties from ADR 0006."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_password
from app.modules.auth.models import RefreshToken
from tests.integration.conftest import DEFAULT_PASSWORD, MakeUser

LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
LOGOUT_URL = "/api/v1/auth/logout"
ME_URL = "/api/v1/users/me"
EMAIL = "jane.doe@example.com"


async def login(client: AsyncClient, email: str = EMAIL, password: str = DEFAULT_PASSWORD) -> str:
    response = await client.post(LOGIN_URL, json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    access_token: str = response.json()["access_token"]
    return access_token


def bearer(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


async def test_full_session_lifecycle(client: AsyncClient, make_user: MakeUser) -> None:
    await make_user()

    access_token = await login(client)
    assert (await client.get(ME_URL, headers=bearer(access_token))).status_code == 200

    refreshed = await client.post(REFRESH_URL)
    assert refreshed.status_code == 200
    new_access_token = refreshed.json()["access_token"]
    assert (await client.get(ME_URL, headers=bearer(new_access_token))).status_code == 200

    assert (await client.post(LOGOUT_URL)).status_code == 204
    assert (await client.post(REFRESH_URL)).status_code == 401


class TestAccountEnumeration:
    async def test_all_login_failures_look_the_same(
        self, client: AsyncClient, make_user: MakeUser
    ) -> None:
        await make_user(email="active@example.com")
        await make_user(email="inactive@example.com", is_active=False)

        attempts = [
            ("unknown@example.com", DEFAULT_PASSWORD),
            ("active@example.com", "wrong password"),
            ("inactive@example.com", DEFAULT_PASSWORD),
        ]
        responses = [
            await client.post(LOGIN_URL, json={"email": email, "password": password})
            for email, password in attempts
        ]

        assert {response.status_code for response in responses} == {401}
        bodies = [response.json() | {"instance": None} for response in responses]
        assert bodies[0] == bodies[1] == bodies[2]

    async def test_unknown_email_still_verifies_a_password_hash(self, client: AsyncClient) -> None:
        # A spy wraps the real function: it records calls and still runs the hashing,
        # which is what keeps the response time equal to a wrong password.
        with patch("app.modules.auth.service.verify_password", wraps=verify_password) as spy:
            await client.post(LOGIN_URL, json={"email": "nobody@example.com", "password": "x"})

        spy.assert_called_once_with("x", None)


class TestRefreshTokenRotation:
    async def test_rotated_token_cannot_be_used_again(
        self, client: AsyncClient, make_user: MakeUser
    ) -> None:
        await make_user()
        await login(client)
        old_token = client.cookies["refresh_token"]
        await client.post(REFRESH_URL)

        client.cookies.set("refresh_token", old_token)
        response = await client.post(REFRESH_URL)

        assert response.status_code == 401

    async def test_reuse_revokes_the_whole_family(
        self, client: AsyncClient, make_user: MakeUser
    ) -> None:
        await make_user()
        await login(client)
        stolen_token = client.cookies["refresh_token"]
        await client.post(REFRESH_URL)  # the legitimate client rotates the token
        current_token = client.cookies["refresh_token"]

        client.cookies.set("refresh_token", stolen_token)
        await client.post(REFRESH_URL)  # the attacker replays the stolen copy

        client.cookies.set("refresh_token", current_token)
        response = await client.post(REFRESH_URL)
        assert response.status_code == 401, "the legitimate token must be revoked as well"

    async def test_reuse_does_not_affect_other_logins(
        self, app: FastAPI, client: AsyncClient, make_user: MakeUser
    ) -> None:
        await make_user()
        await login(client)
        stolen_token = client.cookies["refresh_token"]
        await client.post(REFRESH_URL)
        client.cookies.set("refresh_token", stolen_token)
        await client.post(REFRESH_URL)

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="https://test"
        ) as other_device:
            await login(other_device)
            response = await other_device.post(REFRESH_URL)

        assert response.status_code == 200


class TestRefreshTokenStorage:
    async def test_only_the_hash_is_stored(
        self, client: AsyncClient, make_user: MakeUser, session: AsyncSession
    ) -> None:
        await make_user()
        await login(client)
        token = client.cookies["refresh_token"]

        stored = (await session.scalars(select(RefreshToken.token_hash))).all()

        assert len(stored) == 1
        assert token not in stored[0]

    async def test_expired_refresh_token_is_rejected(
        self, client: AsyncClient, make_user: MakeUser, session: AsyncSession
    ) -> None:
        await make_user()
        await login(client)
        await session.execute(
            update(RefreshToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )

        response = await client.post(REFRESH_URL)

        assert response.status_code == 401

    async def test_deactivated_user_cannot_refresh(
        self, client: AsyncClient, make_user: MakeUser, session: AsyncSession
    ) -> None:
        user = await make_user()
        await login(client)
        user.is_active = False
        await session.flush()

        response = await client.post(REFRESH_URL)

        assert response.status_code == 401


class TestLogout:
    async def test_logout_ends_only_the_current_login(
        self, app: FastAPI, client: AsyncClient, make_user: MakeUser
    ) -> None:
        await make_user()
        await login(client)

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="https://test"
        ) as other_device:
            await login(other_device)
            await other_device.post(LOGOUT_URL)

        response = await client.post(REFRESH_URL)
        assert response.status_code == 200


class TestLoginValidation:
    @pytest.mark.parametrize(
        "payload",
        [
            {"email": "not-an-email", "password": "x"},
            {"email": EMAIL},
            {"email": EMAIL, "password": ""},
            {"email": EMAIL, "password": "x" * 257},
            {"email": EMAIL, "password": "x", "role": "staff"},
        ],
        ids=["invalid-email", "missing-password", "empty-password", "too-long", "extra-field"],
    )
    async def test_invalid_payload_is_rejected(
        self, client: AsyncClient, payload: dict[str, str]
    ) -> None:
        response = await client.post(LOGIN_URL, json=payload)

        assert response.status_code == 422
        assert response.json()["type"] == "urn:problem:validation-error"
