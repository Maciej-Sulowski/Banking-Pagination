import uuid
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.shared.datetimes import UtcDatetime


class Direction(StrEnum):
    INCOMING = "incoming"
    OUTGOING = "outgoing"


class TransactionFilters(BaseModel):
    # A misspelled filter must fail, not silently return unfiltered data.
    model_config = ConfigDict(extra="forbid")

    direction: Direction | None = None
    booked_from: UtcDatetime | None = Field(
        default=None, description="Earliest booking time, inclusive."
    )
    booked_before: UtcDatetime | None = Field(
        default=None, description="Latest booking time, exclusive."
    )


class TransactionQuery(TransactionFilters):
    cursor: str | None = Field(
        default=None, max_length=500, description="`next_cursor` of the previous page."
    )
    limit: int = Field(default=50, ge=1, le=100)


class TransactionPosition(BaseModel):
    """Sort key of a transaction, stored in cursors."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    booked_at: UtcDatetime
    id: uuid.UUID


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booked_at: UtcDatetime
    amount: Decimal = Field(
        description="Positive for incoming money, negative for outgoing.", examples=["-12.30"]
    )
    counterparty: str = Field(examples=["Corner Market"])
    description: str = Field(examples=["Card payment"])
