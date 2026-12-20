import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.accounts.models import Account
from app.modules.transactions.models import Transaction
from app.modules.users.models import User
from scripts import seed_demo_data
from scripts.seed_demo_data import CUSTOMER_EMAIL, DEMO_PASSWORD, STAFF_EMAIL, seed


async def count(session: AsyncSession, model: type[User | Account | Transaction]) -> int:
    return await session.scalar(select(func.count()).select_from(model)) or 0


async def test_balances_match_the_history(session: AsyncSession) -> None:
    await seed(session, customers=3, main_account_transactions=500)

    statement = (
        select(Account.balance, func.coalesce(func.sum(Transaction.amount), 0))
        .outerjoin(Transaction)
        .group_by(Account.id)
    )
    rows = (await session.execute(statement)).all()

    assert len(rows) == 6
    assert all(balance == total for balance, total in rows)


async def test_history_contains_ties(session: AsyncSession) -> None:
    await seed(session, customers=0, main_account_transactions=500)

    distinct = await session.scalar(select(func.count(Transaction.booked_at.distinct())))

    assert distinct is not None
    assert distinct < await count(session, Transaction)


async def test_second_run_changes_nothing(session: AsyncSession) -> None:
    assert await seed(session, customers=3, main_account_transactions=10) is True
    before = [await count(session, model) for model in (User, Account, Transaction)]

    assert await seed(session, customers=3, main_account_transactions=10) is False
    assert [await count(session, model) for model in (User, Account, Transaction)] == before


@pytest.mark.parametrize("email", [CUSTOMER_EMAIL, STAFF_EMAIL])
async def test_demo_users_can_sign_in(
    client: AsyncClient, session: AsyncSession, email: str
) -> None:
    await seed(session, customers=0, main_account_transactions=1)

    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": DEMO_PASSWORD}
    )

    assert response.status_code == 200


async def test_production_is_refused(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    production = settings.model_copy(update={"environment": "production"})
    monkeypatch.setattr(seed_demo_data, "get_settings", lambda: production)

    with pytest.raises(SystemExit, match="production"):
        await seed_demo_data.main()
