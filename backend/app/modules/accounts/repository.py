import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.models import Account


class AccountRepository:
    """Every query takes the owner, so one customer can never read another one's accounts."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_owned(self, owner_id: uuid.UUID) -> Sequence[Account]:
        statement = (
            select(Account)
            .where(Account.owner_id == owner_id)
            .order_by(Account.created_at, Account.name, Account.id)
        )
        return (await self._session.scalars(statement)).all()

    async def get_owned(self, account_id: uuid.UUID, owner_id: uuid.UUID) -> Account | None:
        statement = select(Account).where(Account.id == account_id, Account.owner_id == owner_id)
        return await self._session.scalar(statement)
