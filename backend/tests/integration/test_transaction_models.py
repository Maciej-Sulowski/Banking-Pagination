from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import delete, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from app.modules.accounts.models import Account
from app.modules.transactions.models import Transaction
from app.modules.users.models import User
from tests.integration.conftest import MakeAccount, MakeUser


def build_transaction(account: Account, amount: str = "-12.30") -> Transaction:
    return Transaction(
        account_id=account.id,
        booked_at=datetime(2026, 1, 1, tzinfo=UTC),
        amount=Decimal(amount),
        counterparty="Corner Shop",
        description="Card payment",
    )


async def test_amounts_are_stored_exactly(
    session: AsyncSession, make_user: MakeUser, make_account: MakeAccount
) -> None:
    account = await make_account(await make_user())
    session.add_all(build_transaction(account, "0.10") for _ in range(3))
    await session.flush()

    amounts = (await session.scalars(select(Transaction.amount))).all()

    assert sum(amounts) == Decimal("0.30")


async def test_zero_amount_is_rejected(
    session: AsyncSession, make_user: MakeUser, make_account: MakeAccount
) -> None:
    session.add(build_transaction(await make_account(await make_user()), "0"))

    with pytest.raises(IntegrityError, match="ck_transactions_amount_not_zero"):
        await session.flush()


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"iban": "GB00 TEST 0000 0000 0000"}, "ck_accounts_iban_format"),
        ({"iban": "gb00test00000000000000"}, "ck_accounts_iban_format"),
        ({"currency": "eur"}, "ck_accounts_currency_format"),
    ],
)
async def test_malformed_account_is_rejected(
    make_user: MakeUser, make_account: MakeAccount, values: dict[str, str], constraint: str
) -> None:
    with pytest.raises(IntegrityError, match=constraint):
        await make_account(await make_user(), **values)


async def test_deleting_a_user_never_deletes_financial_records(
    session: AsyncSession, make_user: MakeUser, make_account: MakeAccount
) -> None:
    user = await make_user()
    await make_account(user)

    with pytest.raises(IntegrityError, match="fk_accounts_owner_id_users"):
        await session.execute(delete(User).where(User.id == user.id))


async def test_history_index_matches_the_sort_order(connection: AsyncConnection) -> None:
    indexes = await connection.run_sync(lambda sync: inspect(sync).get_indexes("transactions"))

    # Alembic's model comparison does not check the direction of index columns.
    history = next(i for i in indexes if i["name"] == "ix_transactions_account_id_booked_at_id")
    assert history["column_names"] == ["account_id", "booked_at", "id"]
    assert history.get("column_sorting") == {"booked_at": ("desc",), "id": ("desc",)}
