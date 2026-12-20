import logging
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import decode_access_token, password_needs_rehash
from app.modules.auth.models import RefreshToken, RevocationReason
from tests.integration.conftest import DEFAULT_PASSWORD, MakeUser

LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
LOGOUT_URL = "/api/v1/auth/logout"


async def test_login_returns_access_token_and_sets_refresh_cookie(
    client: AsyncClient, make_user: MakeUser, settings: Settings
) -> None:
    user = await make_user()

    response = await client.post(
        LOGIN_URL, json={"email": user.email, "password": DEFAULT_PASSWORD}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 600
    assert decode_access_token(body["access_token"], settings).sub == user.id
    assert response.headers["cache-control"] == "no-store"

    cookie = response.headers["set-cookie"]
    for attribute in ("HttpOnly", "Secure", "SameSite=strict", "Path=/api/v1/auth"):
        assert attribute in cookie


@pytest.mark.parametrize("email", ["  Jane.Doe@Example.COM ", "jane.doe@bank.local"])
async def test_login_accepts_any_stored_email_in_any_letter_case(
    client: AsyncClient, make_user: MakeUser, email: str
) -> None:
    # Strict validators reject special-use domains such as .local; a user with one must
    # still be able to sign in.
    await make_user(email=email)

    response = await client.post(LOGIN_URL, json={"email": email, "password": DEFAULT_PASSWORD})

    assert response.status_code == 200


async def test_login_upgrades_outdated_password_hash(
    client: AsyncClient, make_user: MakeUser, session: AsyncSession
) -> None:
    user = await make_user()
    user.password_hash = Argon2Hasher(time_cost=1, memory_cost=8192).hash(DEFAULT_PASSWORD)
    await session.flush()

    response = await client.post(
        LOGIN_URL, json={"email": user.email, "password": DEFAULT_PASSWORD}
    )

    assert response.status_code == 200
    await session.refresh(user)
    assert password_needs_rehash(user.password_hash) is False


@pytest.mark.parametrize("email", ["jane\x00@example.com", "jane\x1f@example.com", "jane@"])
async def test_login_rejects_malformed_email(client: AsyncClient, email: str) -> None:
    response = await client.post(LOGIN_URL, json={"email": email, "password": "x"})

    assert response.status_code == 422


async def test_refresh_deletes_expired_refresh_tokens(
    client: AsyncClient, make_user: MakeUser, session: AsyncSession
) -> None:
    user = await make_user()
    await client.post(LOGIN_URL, json={"email": user.email, "password": DEFAULT_PASSWORD})
    await client.post(REFRESH_URL)
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.revocation_reason == RevocationReason.ROTATED)
        .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )

    response = await client.post(REFRESH_URL)

    assert response.status_code == 200
    # The token just rotated and its successor remain.
    assert await session.scalar(select(func.count()).select_from(RefreshToken)) == 2


async def test_login_deletes_expired_refresh_tokens(
    client: AsyncClient, make_user: MakeUser, session: AsyncSession
) -> None:
    user = await make_user()
    credentials = {"email": user.email, "password": DEFAULT_PASSWORD}
    await client.post(LOGIN_URL, json=credentials)
    await session.execute(
        update(RefreshToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )

    await client.post(LOGIN_URL, json=credentials)

    assert await session.scalar(select(func.count()).select_from(RefreshToken)) == 1


async def test_login_with_wrong_password_is_rejected(
    client: AsyncClient, make_user: MakeUser
) -> None:
    user = await make_user()

    response = await client.post(LOGIN_URL, json={"email": user.email, "password": "wrong"})

    assert response.status_code == 401
    assert response.json()["type"] == "urn:problem:invalid-credentials"
    assert response.headers["www-authenticate"] == "Bearer"
    assert "set-cookie" not in response.headers


async def test_refresh_issues_new_tokens(client: AsyncClient, make_user: MakeUser) -> None:
    user = await make_user()
    await client.post(LOGIN_URL, json={"email": user.email, "password": DEFAULT_PASSWORD})
    first_cookie = client.cookies["refresh_token"]

    response = await client.post(REFRESH_URL)

    assert response.status_code == 200
    assert response.json()["access_token"]
    assert client.cookies["refresh_token"] != first_cookie


async def test_refresh_without_cookie_is_rejected(client: AsyncClient) -> None:
    response = await client.post(REFRESH_URL)

    assert response.status_code == 401
    assert response.json()["type"] == "urn:problem:invalid-refresh-token"


async def test_logout_clears_cookie_and_ends_session(
    client: AsyncClient, make_user: MakeUser
) -> None:
    user = await make_user()
    await client.post(LOGIN_URL, json={"email": user.email, "password": DEFAULT_PASSWORD})
    refresh_token = client.cookies["refresh_token"]

    response = await client.post(LOGOUT_URL)

    assert response.status_code == 204
    assert "refresh_token" not in client.cookies
    client.cookies.set("refresh_token", refresh_token)
    reused = await client.post(REFRESH_URL)
    assert reused.status_code == 401


async def test_logout_without_session_succeeds(client: AsyncClient) -> None:
    response = await client.post(LOGOUT_URL)

    assert response.status_code == 204


async def test_refresh_after_logout_is_not_reported_as_reuse(
    client: AsyncClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    user = await make_user()
    await client.post(LOGIN_URL, json={"email": user.email, "password": DEFAULT_PASSWORD})
    refresh_token = client.cookies["refresh_token"]
    await client.post(LOGOUT_URL)
    client.cookies.set("refresh_token", refresh_token)

    with caplog.at_level(logging.WARNING):
        response = await client.post(REFRESH_URL)

    assert response.status_code == 401
    assert "reuse" not in caplog.text


async def test_reuse_of_rotated_token_is_reported(
    client: AsyncClient,
    make_user: MakeUser,
    session: AsyncSession,
    caplog: pytest.LogCaptureFixture,
) -> None:
    user = await make_user()
    await client.post(LOGIN_URL, json={"email": user.email, "password": DEFAULT_PASSWORD})
    rotated_token = client.cookies["refresh_token"]
    await client.post(REFRESH_URL)
    client.cookies.set("refresh_token", rotated_token)

    with caplog.at_level(logging.WARNING):
        response = await client.post(REFRESH_URL)

    assert response.status_code == 401
    assert "reuse detected" in caplog.text
    reasons = set(await session.scalars(select(RefreshToken.revocation_reason)))
    assert reasons == {RevocationReason.ROTATED, RevocationReason.REUSE_DETECTED}
