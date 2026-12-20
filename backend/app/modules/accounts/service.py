import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.models import Account
from app.modules.accounts.repository import AccountRepository


class AccountService:
    def __init__(self, session: AsyncSession) -> None:
        self._accounts = AccountRepository(session)

    async def list_owned(self, owner_id: uuid.UUID) -> Sequence[Account]:
        return await self._accounts.list_owned(owner_id)
