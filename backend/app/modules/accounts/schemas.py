import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str = Field(examples=["Main account"])
    iban: str = Field(examples=["GB82WEST12345698765432"])
    currency: str = Field(description="ISO 4217 code.", examples=["EUR"])
    # Serialised as a string: a JSON number would become a float, which is not exact.
    balance: Decimal = Field(examples=["1234.56"])
