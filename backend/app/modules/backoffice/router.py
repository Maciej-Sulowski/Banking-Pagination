import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.db import SessionDep
from app.modules.auth.dependencies import StaffUser, require_role
from app.modules.backoffice.schemas import CustomerRead
from app.modules.users.filters import CustomerQuery
from app.modules.users.models import UserRole
from app.modules.users.service import UserService
from app.shared.pages import OffsetPage

logger = logging.getLogger(__name__)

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


@router.post("/customers/{customer_id}/deactivate", summary="Deactivate a customer (staff only)")
async def deactivate_customer(
    customer_id: uuid.UUID, staff: StaffUser, service: UserServiceDep
) -> CustomerRead:
    """Block the customer from signing in. Their data is kept. Safe to repeat."""
    customer = await service.deactivate_customer(customer_id)
    logger.info("Customer %s deactivated by staff member %s", customer.id, staff.id)
    return CustomerRead.model_validate(customer)
