import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.modules.accounts.models import Account
from app.modules.accounts.repository import AccountRepository


class AccountService:
    def __init__(self, session: AsyncSession) -> None:
        self._accounts = AccountRepository(session)

    async def list_owned(self, owner_id: uuid.UUID) -> Sequence[Account]:
        return await self._accounts.list_owned(owner_id)

    async def get_owned(self, account_id: uuid.UUID, owner_id: uuid.UUID) -> Account:
        account = await self._accounts.get_owned(account_id, owner_id)
        if account is None:
            # The same answer for another customer's account, so that it does not confirm
            # the account exists.
            raise NotFoundError("Account not found.")
        return account
