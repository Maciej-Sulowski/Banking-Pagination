from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from app.core.config import Settings
from app.modules.accounts.models import Account
from tests.integration.conftest import AddTransactions, MakeAccount, MakeUser, bearer

MAY_1 = datetime(2026, 5, 1, tzinfo=UTC)
DAY = timedelta(days=1)


def url(account: Account) -> str:
    return f"/api/v1/accounts/{account.id}/transactions"


async def test_returns_transactions_newest_first(
    client: AsyncClient,
    make_user: MakeUser,
    make_account: MakeAccount,
    add_transactions: AddTransactions,
    settings: Settings,
) -> None:
    jane = await make_user()
    account = await make_account(jane)
    older, newer = await add_transactions(account, MAY_1, MAY_1 + DAY)

    response = await client.get(url(account), headers=bearer(jane, settings))

    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body["items"]] == [str(newer.id), str(older.id)]
    assert body["next_cursor"] is None
    assert body["items"][1] == {
        "id": str(older.id),
        "booked_at": "2026-05-01T00:00:00Z",
        "amount": "-12.30",
        "counterparty": "Corner Market",
        "description": "Card payment",
    }


async def test_empty_history(
    client: AsyncClient, make_user: MakeUser, make_account: MakeAccount, settings: Settings
) -> None:
    jane = await make_user()

    response = await client.get(url(await make_account(jane)), headers=bearer(jane, settings))

    assert response.json() == {"items": [], "next_cursor": None}


async def test_filters(
    client: AsyncClient,
    make_user: MakeUser,
    make_account: MakeAccount,
    add_transactions: AddTransactions,
    settings: Settings,
) -> None:
    jane = await make_user()
    account = await make_account(jane)
    (salary,) = await add_transactions(account, MAY_1, amount="2500.00")
    first, second = await add_transactions(account, MAY_1, MAY_1 + DAY)

    async def ids(**params: str) -> set[str]:
        response = await client.get(url(account), params=params, headers=bearer(jane, settings))
        assert response.status_code == 200, response.text
        return {item["id"] for item in response.json()["items"]}

    assert await ids(direction="incoming") == {str(salary.id)}
    assert await ids(direction="outgoing") == {str(first.id), str(second.id)}
    assert await ids(booked_from="2026-05-02T00:00:00Z") == {str(second.id)}
    # The end is exclusive, so consecutive ranges never overlap.
    assert await ids(booked_before="2026-05-02T00:00:00Z") == {str(salary.id), str(first.id)}
    # 2 May 02:00 in Warsaw is midnight in UTC.
    assert await ids(booked_from="2026-05-02T02:00:00+02:00") == {str(second.id)}
    assert await ids(direction="incoming", booked_from="2026-05-02T00:00:00Z") == set()


@pytest.mark.parametrize(
    "params",
    [
        {"limit": "0"},
        {"limit": "101"},
        {"direction": "sideways"},
        {"booked_from": "2026-05-01T00:00:00"},
        {"booked_before": "9999-12-31T23:59:59-14:00"},
        {"cursor": "a" * 501},
        {"directoin": "incoming"},
    ],
    ids=[
        "limit-too-small",
        "limit-too-large",
        "unknown-direction",
        "no-time-zone",
        "date-out-of-range",
        "cursor-too-long",
        "misspelled-parameter",
    ],
)
async def test_invalid_parameters_are_rejected(
    client: AsyncClient,
    make_user: MakeUser,
    make_account: MakeAccount,
    settings: Settings,
    params: dict[str, str],
) -> None:
    jane = await make_user()
    account = await make_account(jane)

    response = await client.get(url(account), params=params, headers=bearer(jane, settings))

    assert response.status_code == 422
    assert response.json()["type"] == "urn:problem:validation-error"


@pytest.mark.parametrize("cursor", ["nonsense", ""])
async def test_invalid_cursor_is_rejected(
    client: AsyncClient,
    make_user: MakeUser,
    make_account: MakeAccount,
    settings: Settings,
    cursor: str,
) -> None:
    jane = await make_user()
    account = await make_account(jane)

    response = await client.get(
        url(account), params={"cursor": cursor}, headers=bearer(jane, settings)
    )

    assert response.status_code == 400
    assert response.json()["type"] == "urn:problem:invalid-cursor"


async def test_signing_in_is_required(
    client: AsyncClient, make_user: MakeUser, make_account: MakeAccount
) -> None:
    response = await client.get(url(await make_account(await make_user())))

    assert response.status_code == 401
