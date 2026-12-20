"""Password hashing and token primitives. Knows nothing about users or HTTP."""

import asyncio
import hashlib
import os
import secrets
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import partial
from typing import Literal

import jwt
from pwdlib import PasswordHash
from pydantic import BaseModel, ValidationError

from app.core.config import Settings

JWT_ALGORITHM = "HS256"
JWT_ISSUER = "banking-pagination-api"
JWT_AUDIENCE = "banking-pagination-web"

# Argon2id with the parameters recommended by the library.
_password_hash = PasswordHash.recommended()

# Each hash takes tens of milliseconds of CPU time and 64 MiB of memory. A small pool of
# its own keeps a burst of logins from exhausting either.
_hashing_pool = ThreadPoolExecutor(
    max_workers=min(4, os.process_cpu_count() or 1), thread_name_prefix="password-hashing"
)


async def run_hashing[**P, R](function: Callable[P, R], *args: P.args, **kwargs: P.kwargs) -> R:
    """Run a password function in a thread, so that it does not block the event loop."""
    return await asyncio.get_running_loop().run_in_executor(
        _hashing_pool, partial(function, *args, **kwargs)
    )


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


# Computed at import, so that the first login with an unknown email is not slower than the rest.
_DUMMY_PASSWORD_HASH = _password_hash.hash(secrets.token_urlsafe(16))


def verify_password(password: str, password_hash: str | None) -> bool:
    """Check a password; pass None when the user does not exist.

    The missing-user case still runs a full hash verification, so response
    time does not reveal which email addresses are registered.
    """
    if password_hash is None:
        _password_hash.verify(password, _DUMMY_PASSWORD_HASH)
        return False
    return _password_hash.verify(password, password_hash)


def password_needs_rehash(password_hash: str) -> bool:
    """Tell whether a hash was made with outdated parameters and should be replaced."""
    hasher = _password_hash.current_hasher
    return not hasher.identify(password_hash) or hasher.check_needs_rehash(password_hash)


class AccessTokenClaims(BaseModel):
    sub: uuid.UUID
    role: str
    type: Literal["access"]
    iat: datetime
    exp: datetime


class InvalidTokenError(Exception):
    """The token is malformed, expired, forged or not an access token."""


def create_access_token(
    subject: uuid.UUID, role: str, settings: Settings, now: datetime | None = None
) -> str:
    issued_at = now or datetime.now(UTC)
    payload = {
        "sub": str(subject),
        "role": role,
        "type": "access",
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": issued_at,
        "exp": issued_at + settings.access_token_ttl,
    }
    return jwt.encode(payload, settings.jwt_secret_key.get_secret_value(), JWT_ALGORITHM)


def decode_access_token(token: str, settings: Settings) -> AccessTokenClaims:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            # A fixed list stops a forged token from choosing its own algorithm, such as "none".
            algorithms=[JWT_ALGORITHM],
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
            options={"require": ["sub", "role", "type", "iss", "aud", "iat", "exp"]},
        )
        return AccessTokenClaims.model_validate(payload)
    except (jwt.InvalidTokenError, ValidationError) as exc:
        raise InvalidTokenError from exc


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    # A fast hash is enough here: the token is 256 random bits, so it cannot be
    # guessed, unlike a password. A deterministic hash also allows lookup by value.
    return hashlib.sha256(token.encode()).hexdigest()
