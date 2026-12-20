import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.service import AccountService
from app.modules.transactions.repository import TransactionRepository
from app.modules.transactions.schemas import (
    TransactionPosition,
    TransactionQuery,
    TransactionRead,
)
from app.shared.cursor import decode_cursor, encode_cursor
from app.shared.pages import CursorPage


class TransactionService:
    def __init__(self, session: AsyncSession) -> None:
        self._accounts = AccountService(session)
        self._transactions = TransactionRepository(session)

    async def get_history(
        self, account_id: uuid.UUID, owner_id: uuid.UUID, query: TransactionQuery
    ) -> CursorPage[TransactionRead]:
        after = (
            decode_cursor(query.cursor, TransactionPosition) if query.cursor is not None else None
        )
        account = await self._accounts.get_owned(account_id, owner_id)

        # One extra row tells whether there is a next page, without counting all of them.
        rows = await self._transactions.list_newest_first(
            account.id, query, after=after, limit=query.limit + 1
        )
        page = rows[: query.limit]
        has_next = len(rows) > query.limit
        return CursorPage(
            items=[TransactionRead.model_validate(row) for row in page],
            next_cursor=encode_cursor(TransactionPosition.model_validate(page[-1]))
            if has_next
            else None,
        )
