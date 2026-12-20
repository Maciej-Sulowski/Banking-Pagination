from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.db import SessionDep
from app.modules.auth.dependencies import require_role
from app.modules.backoffice.schemas import CustomerRead
from app.modules.users.filters import CustomerQuery
from app.modules.users.models import UserRole
from app.modules.users.service import UserService
from app.shared.pages import OffsetPage

# The role is checked for the whole router, so a new endpoint cannot be left unprotected.
router = APIRouter(
    prefix="/backoffice",
    tags=["back office"],
    dependencies=[Depends(require_role(UserRole.STAFF))],
)


def get_user_service(session: SessionDep) -> UserService:
    return UserService(session)


UserServiceDep = Annotated[UserService, Depends(get_user_service)]


@router.get("/customers", summary="List customers (staff only)")
async def list_customers(
    query: Annotated[CustomerQuery, Query()], service: UserServiceDep
) -> OffsetPage[CustomerRead]:
    customers, total = await service.list_customers(query)
    return OffsetPage(
        items=[CustomerRead.model_validate(customer) for customer in customers],
        total=total,
        page=query.page,
        page_size=query.page_size,
    )
