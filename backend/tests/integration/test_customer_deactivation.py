import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.users.models import User, UserRole
from tests.integration.conftest import DEFAULT_PASSWORD, MakeUser, bearer


@pytest.fixture
async def staff(make_user: MakeUser) -> User:
    return await make_user(email="staff@example.com", role=UserRole.STAFF)


def url(user_id: uuid.UUID) -> str:
    return f"/api/v1/backoffice/customers/{user_id}/deactivate"


async def test_deactivated_customer_loses_access_at_once(
    client: AsyncClient, staff: User, make_user: MakeUser, settings: Settings
) -> None:
    jane = await make_user()
    credentials = {"email": jane.email, "password": DEFAULT_PASSWORD}
    login = await client.post("/api/v1/auth/login", json=credentials)
    open_session = {"Authorization": f"Bearer {login.json()['access_token']}"}

    response = await client.post(url(jane.id), headers=bearer(staff, settings))

    assert response.status_code == 200
    assert response.json()["is_active"] is False
    assert (await client.get("/api/v1/users/me", headers=open_session)).status_code == 401
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401
    assert (await client.post("/api/v1/auth/login", json=credentials)).status_code == 401


async def test_change_is_committed(
    client: AsyncClient,
    staff: User,
    make_user: MakeUser,
    settings: Settings,
    session: AsyncSession,
) -> None:
    jane = await make_user()
    await session.commit()

    await client.post(url(jane.id), headers=bearer(staff, settings))

    # The test and the application share a session, which would hide a missing commit.
    await session.rollback()
    await session.refresh(jane)
    assert not jane.is_active


async def test_repeating_it_changes_nothing(
    client: AsyncClient, staff: User, make_user: MakeUser, settings: Settings
) -> None:
    jane = await make_user()

    first = await client.post(url(jane.id), headers=bearer(staff, settings))
    second = await client.post(url(jane.id), headers=bearer(staff, settings))

    assert (first.status_code, second.status_code) == (200, 200)
    assert first.json() == second.json()


async def test_staff_cannot_be_deactivated(
    client: AsyncClient,
    staff: User,
    make_user: MakeUser,
    settings: Settings,
    session: AsyncSession,
) -> None:
    colleague = await make_user(email="colleague@example.com", role=UserRole.STAFF)

    responses = [
        await client.post(url(user_id), headers=bearer(staff, settings))
        for user_id in (colleague.id, staff.id, uuid.uuid4())
    ]

    assert [response.status_code for response in responses] == [404, 404, 404]
    await session.refresh(colleague)
    assert colleague.is_active


async def test_customers_cannot_deactivate_anyone(
    client: AsyncClient, make_user: MakeUser, settings: Settings, session: AsyncSession
) -> None:
    jane = await make_user()
    bob = await make_user(email="bob@example.com")

    response = await client.post(url(bob.id), headers=bearer(jane, settings))

    assert response.status_code == 403
    await session.refresh(bob)
    assert bob.is_active
