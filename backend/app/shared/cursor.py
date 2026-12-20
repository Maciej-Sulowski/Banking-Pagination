"""Opaque cursors for keyset pagination.

A cursor holds the sort key of the last row on a page, and the next page starts right after it.
It is encoded so that clients treat it as opaque and the sort key can change later. It is not
encrypted or signed: it must hold only values the client has already seen, and endpoints must
check access to the data without relying on it.
"""

from base64 import b64decode, urlsafe_b64encode

from pydantic import BaseModel

from app.core.errors import AppError


class InvalidCursorError(AppError):
    type = "urn:problem:invalid-cursor"
    title = "Invalid cursor"

    def __init__(self) -> None:
        super().__init__("Use the cursor exactly as returned with the previous page.")


def encode_cursor(position: BaseModel) -> str:
    return urlsafe_b64encode(position.model_dump_json().encode()).rstrip(b"=").decode()


def decode_cursor[Position: BaseModel](cursor: str, position_type: type[Position]) -> Position:
    padding = "=" * (-len(cursor) % 4)
    try:
        data = b64decode(cursor + padding, altchars=b"-_", validate=True)
        return position_type.model_validate_json(data, strict=True)
    # Covers malformed base64, malformed JSON and values of a wrong type.
    except ValueError as exc:
        raise InvalidCursorError from exc
