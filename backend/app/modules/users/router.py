from fastapi import APIRouter

from app.modules.auth.dependencies import CurrentUser
from app.modules.users.schemas import UserRead

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", summary="Get the signed-in user")
async def read_current_user(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)
