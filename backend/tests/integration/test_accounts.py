from decimal import Decimal

from httpx import AsyncClient

from app.core.config import Settings
from tests.integration.conftest import MakeAccount, MakeUser, bearer

ACCOUNTS_URL = "/api/v1/accounts"


async def test_returns_only_the_users_own_accounts(
    client: AsyncClient, make_user: MakeUser, make_account: MakeAccount, settings: Settings
) -> None:
    jane = await make_user()
    bob = await make_user(email="bob@example.com")
    account = await make_account(jane, name="Savings", balance=Decimal("1234.50"))
    await make_account(bob)

    response = await client.get(ACCOUNTS_URL, headers=bearer(jane, settings))

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": str(account.id),
            "name": "Savings",
            "iban": account.iban,
            "currency": "EUR",
            "balance": "1234.50",
        }
    ]


async def test_user_without_accounts_gets_an_empty_list(
    client: AsyncClient, make_user: MakeUser, settings: Settings
) -> None:
    response = await client.get(ACCOUNTS_URL, headers=bearer(await make_user(), settings))

    assert response.status_code == 200
    assert response.json() == []


async def test_signing_in_is_required(client: AsyncClient) -> None:
    response = await client.get(ACCOUNTS_URL)

    assert response.status_code == 401
