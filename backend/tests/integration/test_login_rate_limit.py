import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from tests.integration.conftest import DEFAULT_PASSWORD, MakeUser

LOGIN_URL = "/api/v1/auth/login"


@pytest.fixture
def app(app: FastAPI) -> FastAPI:
    """Application with low limits, so a test needs only a few requests to reach them."""
    app.state.settings = app.state.settings.model_copy(
        update={"login_rate_limit_per_ip": "4/minute", "login_rate_limit_per_email": "2/minute"}
    )
    return app


async def test_too_many_attempts_for_one_email_are_rejected(
    client: AsyncClient, make_user: MakeUser
) -> None:
    user = await make_user()
    for _ in range(2):
        await client.post(LOGIN_URL, json={"email": user.email, "password": "wrong"})

    response = await client.post(
        LOGIN_URL, json={"email": user.email, "password": DEFAULT_PASSWORD}
    )

    # Even the correct password is refused, so a blocked attacker learns nothing.
    assert response.status_code == 429
    assert response.json()["type"] == "urn:problem:too-many-requests"
    assert int(response.headers["retry-after"]) >= 1


async def test_limit_per_email_ignores_letter_case(
    client: AsyncClient, make_user: MakeUser
) -> None:
    await make_user(email="jane.doe@example.com")
    for email in ("jane.doe@example.com", "JANE.DOE@example.com"):
        await client.post(LOGIN_URL, json={"email": email, "password": "wrong"})

    response = await client.post(
        LOGIN_URL, json={"email": "Jane.Doe@Example.com", "password": "wrong"}
    )

    assert response.status_code == 429


async def test_too_many_attempts_from_one_address_are_rejected(client: AsyncClient) -> None:
    for number in range(4):
        await client.post(
            LOGIN_URL, json={"email": f"user{number}@example.com", "password": "wrong"}
        )

    response = await client.post(
        LOGIN_URL, json={"email": "another@example.com", "password": "wrong"}
    )

    assert response.status_code == 429
