from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import SettingsDep
from app.core.db import SessionDep
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import InvalidTokenError, decode_access_token
from app.modules.users.models import User, UserRole
from app.modules.users.repository import UserRepository

# auto_error=False lets missing credentials produce our own 401 in the RFC 9457 format.
bearer_scheme = HTTPBearer(
    auto_error=False, description="Access token returned by `POST /api/v1/auth/login`."
)


class InvalidAccessTokenError(UnauthorizedError):
    type = "urn:problem:invalid-access-token"
    title = "Invalid or expired access token"
    # The error code tells the client to obtain a new token (RFC 6750, section 3.1).
    headers = {"WWW-Authenticate": 'Bearer error="invalid_token"'}  # noqa: RUF012 - read-only


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: SessionDep,
    settings: SettingsDep,
) -> User:
    if credentials is None:
        raise UnauthorizedError

    try:
        claims = decode_access_token(credentials.credentials, settings)
    except InvalidTokenError as exc:
        raise InvalidAccessTokenError from exc

    # Loaded on every request, so deactivation takes effect before the token expires.
    user = await UserRepository(session).get_by_id(claims.sub)
    if user is None or not user.is_active:
        raise InvalidAccessTokenError
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: UserRole) -> Callable[[User], Awaitable[User]]:
    """Build a dependency that allows only users with one of the given roles."""

    async def check_role(user: CurrentUser) -> User:
        # The role comes from the database, not from the token, so a change applies immediately.
        if user.role not in roles:
            raise ForbiddenError
        return user

    return check_role


StaffUser = Annotated[User, Depends(require_role(UserRole.STAFF))]
