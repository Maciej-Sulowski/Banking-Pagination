from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.filters import CustomerQuery
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self._users = UserRepository(session)

    async def list_customers(self, query: CustomerQuery) -> tuple[Sequence[User], int]:
        """Return one page of customers and the number of customers on all pages."""
        return await self._users.list_customers(query), await self._users.count_customers(query)
