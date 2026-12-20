import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.modules.users.filters import CustomerQuery
from app.modules.users.models import User, UserRole
from app.modules.users.repository import UserRepository


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._users = UserRepository(session)

    async def list_customers(self, query: CustomerQuery) -> tuple[Sequence[User], int]:
        """Return one page of customers and the number of customers on all pages."""
        return await self._users.list_customers(query), await self._users.count_customers(query)

    async def deactivate_customer(self, customer_id: uuid.UUID) -> User:
        """Block the customer's access. The account and its history are kept.

        Takes effect at once, because every request and token refresh checks `is_active`.
        """
        # The same lock as in a token refresh, so the two cannot overlap.
        user = await self._users.get_by_id_for_update(customer_id)
        # Staff are reported as missing, so this cannot be used to lock out a colleague.
        if user is None or user.role is not UserRole.CUSTOMER:
            raise NotFoundError("Customer not found.")
        user.is_active = False
        await self._session.commit()
        return user
