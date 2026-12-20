from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime


def to_utc(value: datetime) -> datetime:
    try:
        return value.astimezone(UTC)
    except OverflowError as exc:
        # For example 0001-01-01T00:00+14:00, which is in year 0 in UTC.
        raise ValueError("Date is out of range") from exc


type UtcDatetime = Annotated[AwareDatetime, AfterValidator(to_utc)]
