from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from tests.integration.conftest import DEFAULT_PASSWORD, MakeUser

LOGIN_URL = "/api/v1/auth/login"
EMAIL = "jane.doe@example.com"

type ClientFrom = Callable[[str], AbstractAsyncContextManager[AsyncClient]]


@pytest.fixture
def app(app: FastAPI) -> FastAPI:
    """Application with low limits, so a test needs only a few requests to reach them."""
    app.state.settings = app.state.settings.model_copy(
        update={
            "login_rate_limit_per_ip": "4/minute",
            "login_rate_limit_per_email_and_ip": "2/minute",
            "login_rate_limit_per_email": "3/minute",
        }
    )
    return app


@pytest.fixture
def client_from(app: FastAPI) -> ClientFrom:
    """Open a client that connects from the given IP address."""

    @asynccontextmanager
    async def open_client(ip: str) -> AsyncIterator[AsyncClient]:
        transport = ASGITransport(app=app, client=(ip, 50000))
        async with AsyncClient(transport=transport, base_url="https://test") as client:
            yield client

    return open_client


async def fail_login(client: AsyncClient, email: str = EMAIL) -> None:
    response = await client.post(LOGIN_URL, json={"email": email, "password": "wrong"})
    assert response.status_code == 401


async def test_too_many_failures_for_one_email_are_rejected(
    client: AsyncClient, make_user: MakeUser
) -> None:
    await make_user(email=EMAIL)
    for _ in range(2):
        await fail_login(client)

    response = await client.post(LOGIN_URL, json={"email": EMAIL, "password": DEFAULT_PASSWORD})

    # Even the correct password is refused, so a blocked attacker learns nothing.
    assert response.status_code == 429
    assert response.json()["type"] == "urn:problem:too-many-requests"
    assert int(response.headers["retry-after"]) >= 1


async def test_limit_per_email_ignores_letter_case(
    client: AsyncClient, make_user: MakeUser
) -> None:
    await make_user(email=EMAIL)
    for email in ("jane.doe@example.com", "JANE.DOE@example.com"):
        await fail_login(client, email)

    response = await client.post(
        LOGIN_URL, json={"email": "Jane.Doe@Example.com", "password": "wrong"}
    )

    assert response.status_code == 429


async def test_successful_logins_do_not_use_up_the_account_limit(
    client: AsyncClient, make_user: MakeUser
) -> None:
    await make_user(email=EMAIL)

    for _ in range(3):
        response = await client.post(LOGIN_URL, json={"email": EMAIL, "password": DEFAULT_PASSWORD})
        assert response.status_code == 200


async def test_failures_from_another_address_do_not_lock_the_owner_out(
    client_from: ClientFrom, make_user: MakeUser
) -> None:
    await make_user(email=EMAIL)
    async with client_from("203.0.113.66") as attacker:
        for _ in range(2):
            await fail_login(attacker)
        blocked = await attacker.post(LOGIN_URL, json={"email": EMAIL, "password": "wrong"})

    async with client_from("198.51.100.7") as owner:
        response = await owner.post(LOGIN_URL, json={"email": EMAIL, "password": DEFAULT_PASSWORD})

    assert blocked.status_code == 429
    assert response.status_code == 200


async def test_failures_spread_over_many_addresses_hit_the_account_limit(
    client_from: ClientFrom, make_user: MakeUser
) -> None:
    await make_user(email=EMAIL)
    for number in range(3):
        async with client_from(f"203.0.113.{number}") as attacker:
            await fail_login(attacker)

    async with client_from("198.51.100.7") as owner:
        response = await owner.post(LOGIN_URL, json={"email": EMAIL, "password": DEFAULT_PASSWORD})

    assert response.status_code == 429


async def test_too_many_attempts_from_one_address_are_rejected(client: AsyncClient) -> None:
    for number in range(4):
        await fail_login(client, f"user{number}@example.com")

    response = await client.post(
        LOGIN_URL, json={"email": "another@example.com", "password": "wrong"}
    )

    assert response.status_code == 429
