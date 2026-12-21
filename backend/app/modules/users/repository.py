import uuid
from collections.abc import Sequence

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.email import normalize_email
from app.modules.users.filters import CustomerQuery, CustomerSort, CustomerStatus, SortOrder
from app.modules.users.models import User, UserRole

# Only these columns can be sorted by. The request never reaches the SQL text.
SORT_COLUMNS = {
    CustomerSort.FULL_NAME: User.full_name,
    CustomerSort.EMAIL: User.email,
    CustomerSort.CREATED_AT: User.created_at,
}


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

    async def list_customers(self, query: CustomerQuery) -> Sequence[User]:
        column = SORT_COLUMNS[query.sort]
        statement = (
            select(User)
            .where(*self._customer_conditions(query))
            .order_by(
                column.desc() if query.order is SortOrder.DESC else column.asc(),
                # Makes the order of customers with the same name fixed. Otherwise one of
                # them could show up on two pages and another on none.
                User.id,
            )
            .limit(query.page_size)
            .offset((query.page - 1) * query.page_size)
        )
        return (await self._session.scalars(statement)).all()

    async def count_customers(self, query: CustomerQuery) -> int:
        statement = select(func.count()).select_from(User).where(*self._customer_conditions(query))
        return (await self._session.execute(statement)).scalar_one()

    @staticmethod
    def _customer_conditions(query: CustomerQuery) -> list[ColumnElement[bool]]:
        conditions: list[ColumnElement[bool]] = [User.role == UserRole.CUSTOMER]
        if query.status is not CustomerStatus.ALL:
            conditions.append(User.is_active.is_(query.status is CustomerStatus.ACTIVE))
        if query.search:
            # autoescape keeps "%" and "_" from acting as wildcards.
            conditions.append(
                or_(
                    User.full_name.icontains(query.search, autoescape=True),
                    User.email.icontains(query.search, autoescape=True),
                )
            )
        return conditions
