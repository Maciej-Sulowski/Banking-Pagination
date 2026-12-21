"""How offset pagination behaves when the data changes between two pages (ADR 0007)."""

from collections.abc import Awaitable, Callable

import pytest
from httpx import AsyncClient

from app.core.config import Settings
from app.modules.users.models import User, UserRole
from tests.integration.conftest import MakeUser, bearer

CUSTOMERS_URL = "/api/v1/backoffice/customers"

type GetPage = Callable[[int], Awaitable[list[str]]]


@pytest.fixture
async def staff(make_user: MakeUser) -> User:
    return await make_user(email="staff@example.com", role=UserRole.STAFF)


@pytest.fixture
def get_page(client: AsyncClient, staff: User, settings: Settings) -> GetPage:
    async def get(page: int) -> list[str]:
        response = await client.get(
            CUSTOMERS_URL,
            params={"page": page, "page_size": 2},
            headers=bearer(staff, settings),
        )
        return [customer["email"][0] for customer in response.json()["items"]]

    return get


async def test_deactivation_shifts_the_following_pages(
    client: AsyncClient, staff: User, make_user: MakeUser, settings: Settings, get_page: GetPage
) -> None:
    customers = {
        name: await make_user(email=f"{name}@example.com", full_name=name) for name in "abcde"
    }
    assert await get_page(1) == ["a", "b"]

    await client.post(
        f"{CUSTOMERS_URL}/{customers['a'].id}/deactivate", headers=bearer(staff, settings)
    )

    # "c" was first on page 2, but has moved to page 1: going straight on to page 2 misses it.
    assert await get_page(2) == ["d", "e"]
    # Loading page 1 again brings it back, which is what the frontend does.
    assert await get_page(1) == ["b", "c"]


async def test_new_customer_repeats_a_row_on_the_next_page(
    make_user: MakeUser, get_page: GetPage
) -> None:
    for name in "bcde":
        await make_user(email=f"{name}@example.com", full_name=name)
    assert await get_page(1) == ["b", "c"]

    await make_user(email="a@example.com", full_name="a")

    assert await get_page(2) == ["c", "d"]


async def test_customers_with_the_same_name_appear_exactly_once(
    make_user: MakeUser, get_page: GetPage
) -> None:
    # All of them are called Jane Doe, so only the tie-breaker orders them.
    customers = [await make_user(email=f"{name}@example.com") for name in "abcdefg"]

    pages = [await get_page(page) for page in range(1, 5)]

    expected = [customer.email[0] for customer in sorted(customers, key=lambda c: c.id)]
    assert [email for page in pages for email in page] == expected
