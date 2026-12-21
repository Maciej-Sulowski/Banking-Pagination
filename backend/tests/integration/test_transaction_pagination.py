import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import Settings
from app.modules.accounts.models import Account
from app.modules.users.models import User, UserRole
from tests.integration.conftest import AddTransactions, MakeAccount, MakeUser, bearer

MAY_1 = datetime(2026, 5, 1, tzinfo=UTC)
HOUR = timedelta(hours=1)

type GetPage = Callable[..., Awaitable[dict[str, Any]]]


@pytest.fixture
async def jane(make_user: MakeUser) -> User:
    return await make_user()


@pytest.fixture
async def account(jane: User, make_account: MakeAccount) -> Account:
    return await make_account(jane)


@pytest.fixture
def get_page(client: AsyncClient, jane: User, account: Account, settings: Settings) -> GetPage:
    async def get(cursor: str | None = None, **params: str | int) -> dict[str, Any]:
        response = await client.get(
            f"/api/v1/accounts/{account.id}/transactions",
            params=params | ({"cursor": cursor} if cursor else {}),
            headers=bearer(jane, settings),
        )
        assert response.status_code == 200, response.text
        page: dict[str, Any] = response.json()
        return page

    return get


async def read_all(get_page: GetPage, **params: str | int) -> list[str]:
    """Follow the cursors to the end and return the IDs in the order received."""
    ids: list[str] = []
    cursors: list[str] = []
    while True:
        page = await get_page(cursors[-1] if cursors else None, **params)
        ids += [item["id"] for item in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            return ids
        assert cursor not in cursors, "a repeated cursor would never reach the end"
        cursors.append(cursor)


@pytest.mark.parametrize("limit", [1, 2, 3, 7, 100])
async def test_rows_booked_at_the_same_moment_are_neither_skipped_nor_repeated(
    get_page: GetPage, account: Account, add_transactions: AddTransactions, limit: int
) -> None:
    times = [MAY_1, MAY_1, MAY_1, MAY_1, MAY_1, MAY_1 + HOUR, MAY_1 + HOUR]
    transactions = await add_transactions(account, *times)

    ids = await read_all(get_page, limit=limit)

    expected = sorted(transactions, key=lambda t: (t.booked_at, t.id), reverse=True)
    assert ids == [str(transaction.id) for transaction in expected]


async def test_rows_one_microsecond_apart_stay_in_order(
    get_page: GetPage, account: Account, add_transactions: AddTransactions
) -> None:
    times = [MAY_1 + timedelta(microseconds=offset) for offset in range(5)]
    transactions = await add_transactions(account, *times)

    assert await read_all(get_page, limit=1) == [str(t.id) for t in reversed(transactions)]


async def test_full_last_page_has_no_cursor(
    get_page: GetPage, account: Account, add_transactions: AddTransactions
) -> None:
    await add_transactions(account, *[MAY_1] * 4)

    first = await get_page(limit=2)
    last = await get_page(first["next_cursor"], limit=2)

    assert len(last["items"]) == 2
    assert last["next_cursor"] is None


async def test_new_transactions_do_not_shift_the_following_pages(
    get_page: GetPage, account: Account, add_transactions: AddTransactions
) -> None:
    transactions = await add_transactions(account, *(MAY_1 + HOUR * n for n in range(6)))
    first = await get_page(limit=3)

    # With OFFSET 3, the next page would now repeat all rows of the first one.
    await add_transactions(account, *[MAY_1 + HOUR * 10] * 3)
    second = await get_page(first["next_cursor"], limit=3)

    seen = [item["id"] for item in first["items"] + second["items"]]
    assert seen == [str(transaction.id) for transaction in reversed(transactions)]


async def test_filters_apply_to_every_page(
    get_page: GetPage, account: Account, add_transactions: AddTransactions
) -> None:
    incoming = []
    for hour in range(5):
        incoming += await add_transactions(account, MAY_1 + HOUR * hour, amount="10.00")
        await add_transactions(account, MAY_1 + HOUR * hour, amount="-10.00")

    ids = await read_all(get_page, limit=2, direction="incoming")

    assert ids == [str(transaction.id) for transaction in reversed(incoming)]


@pytest.mark.parametrize("role", list(UserRole))
async def test_another_users_account_looks_like_a_missing_one(
    client: AsyncClient,
    account: Account,
    make_user: MakeUser,
    add_transactions: AddTransactions,
    settings: Settings,
    role: UserRole,
) -> None:
    await add_transactions(account, MAY_1)
    stranger = await make_user(email="stranger@example.com", role=role)

    responses = [
        await client.get(
            f"/api/v1/accounts/{account_id}/transactions", headers=bearer(stranger, settings)
        )
        for account_id in (account.id, uuid.uuid4())
    ]

    assert [response.status_code for response in responses] == [404, 404]
    foreign, missing = ({**r.json(), "instance": None} for r in responses)
    assert foreign == missing


async def test_cursor_from_another_account_gives_no_access_to_it(
    client: AsyncClient,
    get_page: GetPage,
    account: Account,
    make_user: MakeUser,
    make_account: MakeAccount,
    add_transactions: AddTransactions,
    settings: Settings,
) -> None:
    await add_transactions(account, *[MAY_1 + HOUR] * 3)
    cursor = (await get_page(limit=1))["next_cursor"]
    bob = await make_user(email="bob@example.com")
    bobs_account = await make_account(bob)
    (bobs_transaction,) = await add_transactions(bobs_account, MAY_1)

    response = await client.get(
        f"/api/v1/accounts/{bobs_account.id}/transactions",
        params={"cursor": cursor},
        headers=bearer(bob, settings),
    )

    assert [item["id"] for item in response.json()["items"]] == [str(bobs_transaction.id)]


async def test_a_page_is_read_from_the_index_without_sorting(
    get_page: GetPage,
    account: Account,
    add_transactions: AddTransactions,
    connection: AsyncConnection,
) -> None:
    await add_transactions(account, *(MAY_1 + HOUR * n for n in range(3)))
    cursor = (await get_page(limit=1))["next_cursor"]
    # With so few rows PostgreSQL would otherwise read the whole table.
    await connection.execute(text("SET LOCAL enable_seqscan = off"))
    await connection.execute(text("SET LOCAL enable_bitmapscan = off"))
    queries: list[tuple[str, Any]] = []

    def record(_conn: Any, _cursor: Any, statement: str, parameters: Any, *_: Any) -> None:
        if "FROM transactions" in statement:
            queries.append((statement, parameters))

    event.listen(connection.sync_connection, "before_cursor_execute", record)
    await get_page(cursor, limit=1)
    event.remove(connection.sync_connection, "before_cursor_execute", record)

    ((statement, parameters),) = queries
    # Without the id, ties come out right only as long as PostgreSQL picks this very index.
    assert "ORDER BY transactions.booked_at DESC, transactions.id DESC" in statement
    plan = "\n".join(
        (await connection.exec_driver_sql(f"EXPLAIN {statement}", parameters)).scalars()
    )
    assert "Index Scan using ix_transactions_account_id_booked_at_id" in plan
    # The cursor must narrow down the index scan, not filter the rows it returns.
    index_condition = next(line for line in plan.splitlines() if "Index Cond" in line)
    assert "ROW(booked_at, id) <" in index_condition
    assert "Sort" not in plan
