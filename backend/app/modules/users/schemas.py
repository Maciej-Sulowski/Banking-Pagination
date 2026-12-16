import uuid

from pydantic import BaseModel, ConfigDict

from app.modules.users.models import UserRole


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    # Not EmailStr: a stored address must always be returned, even one a strict
    # validator rejects, such as an address on a .local domain.
    email: str
    full_name: str
    role: UserRole
