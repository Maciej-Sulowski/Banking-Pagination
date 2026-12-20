import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.shared.datetimes import UtcDatetime


class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str = Field(examples=["Jane Doe"])
    email: str = Field(examples=["jane.doe@example.com"])
    is_active: bool
    created_at: UtcDatetime
