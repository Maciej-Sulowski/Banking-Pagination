from typing import Any

import pytest
from httpx import AsyncClient

from app.core.config import Settings
from app.modules.users.models import User, UserRole
from tests.integration.conftest import MakeUser, bearer

CUSTOMERS_URL = "/api/v1/backoffice/customers"


@pytest.fixture
async def staff(make_user: MakeUser) -> User:
    return await make_user(email="staff@example.com", role=UserRole.STAFF, full_name="Sam Staff")


async def get_customers(
    client: AsyncClient, staff: User, settings: Settings, **params: str | int
) -> dict[str, Any]:
    response = await client.get(CUSTOMERS_URL, params=params, headers=bearer(staff, settings))
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def names(page: dict[str, Any]) -> list[str]:
    return [customer["full_name"] for customer in page["items"]]


async def test_lists_active_customers_without_staff(
    client: AsyncClient, staff: User, make_user: MakeUser, settings: Settings
) -> None:
    jane = await make_user()
    await make_user(email="gone@example.com", is_active=False)

    page = await get_customers(client, staff, settings)

    assert (page["total"], page["page"], page["page_size"]) == (1, 1, 20)
    (customer,) = page["items"]
    assert customer.pop("created_at").endswith("Z")
    # In particular, the password hash must never be part of the response.
    assert customer == {
        "id": str(jane.id),
        "full_name": "Jane Doe",
        "email": "jane.doe@example.com",
        "is_active": True,
    }


async def test_sorting_and_pages(
    client: AsyncClient, staff: User, make_user: MakeUser, settings: Settings
) -> None:
    for index, name in enumerate(["Carla", "Adam", "Emma", "Ben", "Dora"]):
        await make_user(email=f"{index}@example.com", full_name=name)

    first = await get_customers(client, staff, settings, page_size=2)
    last = await get_customers(client, staff, settings, page_size=2, page=3)
    after_last = await get_customers(client, staff, settings, page_size=2, page=4)
    by_email = await get_customers(client, staff, settings, sort="email", order="desc")

    assert (names(first), first["total"]) == (["Adam", "Ben"], 5)
    assert (names(last), last["total"]) == (["Emma"], 5)
    assert (names(after_last), after_last["total"]) == ([], 5)
    assert names(by_email) == ["Dora", "Ben", "Emma", "Adam", "Carla"]


@pytest.mark.parametrize(
    ("status", "expected"),
    [("active", ["Adam"]), ("inactive", ["Ben"]), ("all", ["Adam", "Ben"])],
)
async def test_status_filter(
    client: AsyncClient,
    staff: User,
    make_user: MakeUser,
    settings: Settings,
    status: str,
    expected: list[str],
) -> None:
    await make_user(email="adam@example.com", full_name="Adam")
    await make_user(email="ben@example.com", full_name="Ben", is_active=False)

    page = await get_customers(client, staff, settings, status=status)

    assert names(page) == expected
    assert page["total"] == len(expected)


@pytest.mark.parametrize(
    ("search", "expected"),
    [
        ("ANNA", ["Anna Berg"]),
        (" anna ", ["Anna Berg"]),
        ("percent@", ["100% Real"]),
        # Wildcards of the LIKE operator are searched for literally.
        ("%", ["100% Real"]),
        ("_", ["Snake_Case"]),
        ("\\", []),
        ("' OR 1=1 --", []),
        ("", ["100% Real", "Anna Berg", "Snake_Case"]),
    ],
)
async def test_search(
    client: AsyncClient,
    staff: User,
    make_user: MakeUser,
    settings: Settings,
    search: str,
    expected: list[str],
) -> None:
    await make_user(email="berg@example.com", full_name="Anna Berg")
    await make_user(email="percent@example.com", full_name="100% Real")
    await make_user(email="snake@example.com", full_name="Snake_Case")

    page = await get_customers(client, staff, settings, search=search)

    assert sorted(names(page)) == expected
    assert page["total"] == len(expected)


@pytest.mark.parametrize(
    "params",
    [
        {"page": "0"},
        {"page": "10001"},
        {"page_size": "101"},
        {"sort": "password_hash"},
        {"sort": "full_name; DROP TABLE users"},
        {"order": "random()"},
        {"search": "a" * 101},
        {"search": "a\x00"},
        {"serach": "jane"},
    ],
)
async def test_invalid_parameters_are_rejected(
    client: AsyncClient, staff: User, settings: Settings, params: dict[str, str]
) -> None:
    response = await client.get(CUSTOMERS_URL, params=params, headers=bearer(staff, settings))

    assert response.status_code == 422


async def test_customers_have_no_access(
    client: AsyncClient, make_user: MakeUser, settings: Settings
) -> None:
    response = await client.get(CUSTOMERS_URL, headers=bearer(await make_user(), settings))

    assert response.status_code == 403
    assert (await client.get(CUSTOMERS_URL)).status_code == 401
