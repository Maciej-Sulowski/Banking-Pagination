from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import create_access_token
from app.modules.auth.dependencies import StaffUser
from app.modules.users.models import User, UserRole
from tests.integration.conftest import MakeUser

ME_URL = "/api/v1/users/me"


def bearer(user: User, settings: Settings, **kwargs: datetime) -> dict[str, str]:
    token = create_access_token(user.id, user.role.value, settings, **kwargs)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def app(app: FastAPI) -> FastAPI:
    @app.get("/staff-only")
    async def staff_only(user: StaffUser) -> str:
        return user.role.value

    return app


async def test_me_returns_the_signed_in_user(
    client: AsyncClient, make_user: MakeUser, settings: Settings
) -> None:
    user = await make_user()

    response = await client.get(ME_URL, headers=bearer(user, settings))

    assert response.status_code == 200
    assert response.json() == {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "role": "customer",
    }


async def test_me_returns_email_on_special_use_domain(
    client: AsyncClient, make_user: MakeUser, settings: Settings
) -> None:
    user = await make_user(email="jane.doe@bank.local")

    response = await client.get(ME_URL, headers=bearer(user, settings))

    assert response.status_code == 200
    assert response.json()["email"] == "jane.doe@bank.local"


async def test_missing_token_is_rejected(client: AsyncClient) -> None:
    response = await client.get(ME_URL)

    assert response.status_code == 401
    assert response.json()["type"] == "urn:problem:unauthorized"
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "authorization", ["Bearer not-a-jwt", "Basic dXNlcjpwYXNz"], ids=["malformed", "wrong-scheme"]
)
async def test_invalid_credentials_are_rejected(client: AsyncClient, authorization: str) -> None:
    response = await client.get(ME_URL, headers={"Authorization": authorization})

    assert response.status_code == 401


async def test_expired_token_is_rejected(
    client: AsyncClient, make_user: MakeUser, settings: Settings
) -> None:
    user = await make_user()
    issued_long_ago = datetime.now(UTC) - timedelta(hours=1)

    response = await client.get(ME_URL, headers=bearer(user, settings, now=issued_long_ago))

    assert response.status_code == 401
    assert response.json()["type"] == "urn:problem:invalid-access-token"
    assert response.headers["www-authenticate"] == 'Bearer error="invalid_token"'


async def test_deactivated_user_is_rejected_before_token_expires(
    client: AsyncClient, make_user: MakeUser, settings: Settings, session: AsyncSession
) -> None:
    user = await make_user()
    headers = bearer(user, settings)

    user.is_active = False
    await session.flush()

    response = await client.get(ME_URL, headers=headers)

    assert response.status_code == 401


async def test_role_guard_rejects_customer(
    client: AsyncClient, make_user: MakeUser, settings: Settings
) -> None:
    customer = await make_user(role=UserRole.CUSTOMER)

    response = await client.get("/staff-only", headers=bearer(customer, settings))

    assert response.status_code == 403
    assert response.json()["type"] == "urn:problem:forbidden"


async def test_role_guard_allows_staff(
    client: AsyncClient, make_user: MakeUser, settings: Settings
) -> None:
    staff = await make_user(email="staff@example.com", role=UserRole.STAFF)

    response = await client.get("/staff-only", headers=bearer(staff, settings))

    assert response.status_code == 200
    assert response.json() == "staff"
