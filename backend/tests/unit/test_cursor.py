import uuid
from base64 import urlsafe_b64encode
from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import BaseModel, ConfigDict

from app.shared.cursor import InvalidCursorError, decode_cursor, encode_cursor
from app.shared.datetimes import UtcDatetime


class Position(BaseModel):
    model_config = ConfigDict(extra="forbid")

    at: UtcDatetime
    id: uuid.UUID


ID = uuid.UUID("3f2504e0-4f89-41d3-9a0c-0305e82c3301")


def encode(text: str) -> str:
    return urlsafe_b64encode(text.encode()).rstrip(b"=").decode()


def test_round_trip_keeps_microseconds() -> None:
    # Losing precision would skip or repeat rows booked within the same second.
    position = Position(at=datetime(2026, 1, 2, 3, 4, 5, 678901, tzinfo=UTC), id=ID)

    assert decode_cursor(encode_cursor(position), Position) == position


def test_time_zone_is_normalized() -> None:
    warsaw = timezone(timedelta(hours=1))
    position = Position(at=datetime(2026, 1, 2, 1, tzinfo=warsaw), id=ID)

    assert decode_cursor(encode_cursor(position), Position).at.isoformat() == (
        "2026-01-02T00:00:00+00:00"
    )


def test_cursor_is_safe_in_a_url() -> None:
    class Text(BaseModel):
        value: str

    # These characters encode to "+" and "/" in the standard base64 alphabet.
    cursor = encode_cursor(Text(value="~~~???>>>"))

    assert cursor.replace("-", "").replace("_", "").isalnum()
    assert decode_cursor(cursor, Text).value == "~~~???>>>"


@pytest.mark.parametrize(
    "cursor",
    [
        "",
        "a",
        "not base64!",
        "zażółć",
        "\x00",
        encode("not json"),
        encode("null"),
        encode("[]"),
        encode("{}"),
        encode(f'{{"at": "2026-01-01T00:00:00Z", "id": "{ID}", "extra": 1}}'),
        encode('{"at": "2026-01-01T00:00:00Z", "id": "1 OR 1=1"}'),
        encode(f'{{"at": "2026-01-01T00:00:00", "id": "{ID}"}}'),
        encode(f'{{"at": "0001-01-01T00:00:00+14:00", "id": "{ID}"}}'),
        encode(f'{{"at": 1767225600, "id": "{ID}"}}'),
        "gICA",
        encode("[" * 100_000),
    ],
    ids=[
        "empty",
        "truncated",
        "not-base64",
        "not-ascii",
        "nul",
        "not-json",
        "null",
        "list",
        "missing-fields",
        "extra-field",
        "bad-id",
        "no-time-zone",
        "out-of-range",
        "timestamp",
        "not-utf8",
        "deeply-nested",
    ],
)
def test_tampered_cursor_is_rejected(cursor: str) -> None:
    with pytest.raises(InvalidCursorError):
        decode_cursor(cursor, Position)
