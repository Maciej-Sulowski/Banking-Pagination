import uuid
from collections.abc import Sequence

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.transactions.models import Transaction
from app.modules.transactions.schemas import Direction, TransactionFilters, TransactionPosition


class TransactionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_newest_first(
        self,
        account_id: uuid.UUID,
        filters: TransactionFilters,
        *,
        after: TransactionPosition | None,
        limit: int,
    ) -> Sequence[Transaction]:
        statement = select(Transaction).where(Transaction.account_id == account_id)

        if filters.direction is Direction.INCOMING:
            statement = statement.where(Transaction.amount > 0)
        elif filters.direction is Direction.OUTGOING:
            statement = statement.where(Transaction.amount < 0)
        if filters.booked_from is not None:
            statement = statement.where(Transaction.booked_at >= filters.booked_from)
        if filters.booked_before is not None:
            statement = statement.where(Transaction.booked_at < filters.booked_before)
        if after is not None:
            # Comparing both columns as one row lets PostgreSQL jump to this place in the index.
            # Comparing only booked_at would skip transactions booked at the same moment.
            statement = statement.where(
                tuple_(Transaction.booked_at, Transaction.id) < (after.booked_at, after.id)
            )

        statement = statement.order_by(Transaction.booked_at.desc(), Transaction.id.desc())
        return (await self._session.scalars(statement.limit(limit))).all()
