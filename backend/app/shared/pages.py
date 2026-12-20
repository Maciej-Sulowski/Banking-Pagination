from collections.abc import Sequence

from pydantic import BaseModel, Field


class CursorPage[Item](BaseModel):
    """A page without a total count, which would mean reading the whole history each time."""

    items: Sequence[Item]
    next_cursor: str | None = Field(
        description="Pass as `cursor` to get the next page. Null on the last page."
    )
