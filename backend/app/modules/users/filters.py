from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class CustomerStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ALL = "all"


class CustomerSort(StrEnum):
    FULL_NAME = "full_name"
    EMAIL = "email"
    CREATED_AT = "created_at"


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


# PostgreSQL cannot store NUL in text, so searching for it would be a database error.
type SearchText = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=100, pattern=r"^[^\x00]*$")
]


class CustomerQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Both limits bound the number of rows the database has to skip.
    page: int = Field(default=1, ge=1, le=10_000)
    page_size: int = Field(default=20, ge=1, le=100)
    sort: CustomerSort = CustomerSort.FULL_NAME
    order: SortOrder = SortOrder.ASC
    status: CustomerStatus = CustomerStatus.ACTIVE
    search: SearchText = Field(default="", description="Part of the name or email address.")
