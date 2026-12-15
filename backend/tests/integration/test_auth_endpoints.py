from httpx import AsyncClient

from app.core.config import Settings
from app.core.security import decode_access_token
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
