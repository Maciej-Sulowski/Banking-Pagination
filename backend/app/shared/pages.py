from collections.abc import Sequence

from pydantic import BaseModel, Field


class CursorPage[Item](BaseModel):
    """A page without a total count, which would mean reading the whole history each time."""

    items: Sequence[Item]
    next_cursor: str | None = Field(
        description="Pass as `cursor` to get the next page. Null on the last page."
    )


class OffsetPage[Item](BaseModel):
    """A numbered page. A page after the last one is empty, not an error."""

    items: Sequence[Item]
    total: int = Field(description="Number of matching items on all pages.", examples=[137])
    page: int = Field(examples=[1])
    page_size: int = Field(examples=[20])
