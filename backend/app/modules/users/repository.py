import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.email import normalize_email
from app.modules.users.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return await self._session.get(User, user_id)

    async def get_by_id_for_update(self, user_id: uuid.UUID) -> User | None:
        """Lock the user until the transaction ends, and read their current state."""
        statement = (
            select(User)
            .where(User.id == user_id)
            # NO KEY UPDATE, so that inserts referencing the user are not blocked.
            .with_for_update(key_share=True)
            .execution_options(populate_existing=True)
        )
        return await self._session.scalar(statement)

    async def get_by_email(self, email: str) -> User | None:
        statement = select(User).where(User.email == normalize_email(email))
        return await self._session.scalar(statement)

    async def add(self, user: User) -> User:
        self._session.add(user)
        await self._session.flush()
        return user
