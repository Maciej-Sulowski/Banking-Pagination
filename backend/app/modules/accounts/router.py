from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.db import SessionDep
from app.modules.accounts.schemas import AccountRead
from app.modules.accounts.service import AccountService
from app.modules.auth.dependencies import CurrentUser

router = APIRouter(prefix="/accounts", tags=["accounts"])


def get_account_service(session: SessionDep) -> AccountService:
    return AccountService(session)


AccountServiceDep = Annotated[AccountService, Depends(get_account_service)]


@router.get("", summary="List the signed-in user's accounts")
async def list_accounts(user: CurrentUser, service: AccountServiceDep) -> list[AccountRead]:
    # Not paginated: a customer has only a handful of accounts.
    return [AccountRead.model_validate(account) for account in await service.list_owned(user.id)]
