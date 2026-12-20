import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.db import SessionDep
from app.modules.auth.dependencies import CurrentUser
from app.modules.transactions.schemas import TransactionQuery, TransactionRead
from app.modules.transactions.service import TransactionService
from app.shared.pages import CursorPage

router = APIRouter(prefix="/accounts/{account_id}/transactions", tags=["transactions"])


def get_transaction_service(session: SessionDep) -> TransactionService:
    return TransactionService(session)


TransactionServiceDep = Annotated[TransactionService, Depends(get_transaction_service)]


@router.get("", summary="List an account's transactions, newest first")
async def list_transactions(
    account_id: uuid.UUID,
    query: Annotated[TransactionQuery, Query()],
    user: CurrentUser,
    service: TransactionServiceDep,
) -> CursorPage[TransactionRead]:
    """Return 404 for another customer's account, as for one that does not exist."""
    return await service.get_history(account_id, user.id, query)
