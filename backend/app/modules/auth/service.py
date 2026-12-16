import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import UnauthorizedError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    password_needs_rehash,
    verify_password,
)
from app.modules.auth.models import RefreshToken, RevocationReason
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.users.models import User
from app.modules.users.repository import UserRepository

logger = logging.getLogger(__name__)


class InvalidCredentialsError(UnauthorizedError):
    type = "urn:problem:invalid-credentials"
    title = "Invalid email or password"


class InvalidRefreshTokenError(UnauthorizedError):
    type = "urn:problem:invalid-refresh-token"
    title = "Session expired"


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._users = UserRepository(session)
        self._refresh_tokens = RefreshTokenRepository(session)

    async def login(self, email: str, password: str) -> IssuedTokens:
        user = await self._users.get_by_email(email)
        password_valid = verify_password(password, user.password_hash if user else None)
        # One error for every failure, so the response does not reveal which accounts exist.
        if user is None or not password_valid or not user.is_active:
            raise InvalidCredentialsError

        if password_needs_rehash(user.password_hash):
            # The only moment the plain password is known, so the only chance to upgrade.
            user.password_hash = hash_password(password)

        now = datetime.now(UTC)
        # Done here rather than by a scheduled job: the user's rows are already being touched.
        await self._refresh_tokens.delete_expired_for_user(user.id, now)
        tokens = await self._issue_tokens(user, family_id=uuid.uuid4(), now=now)
        await self._session.commit()
        return tokens

    async def refresh(self, refresh_token: str) -> IssuedTokens:
        now = datetime.now(UTC)
        stored = await self._refresh_tokens.get_by_hash_for_update(
            hash_refresh_token(refresh_token)
        )
        if stored is None:
            raise InvalidRefreshTokenError

        if stored.revoked_at is not None:
            if stored.revocation_reason is RevocationReason.ROTATED:
                # A rotated token came back, so a copy of it was stolen.
                logger.warning("Refresh token reuse detected, revoking family %s", stored.family_id)
                await self._revoke_family_and_commit(
                    stored.family_id, now, RevocationReason.REUSE_DETECTED
                )
            # Any other reason, such as logout, means the session simply ended.
            raise InvalidRefreshTokenError

        if stored.expires_at <= now:
            raise InvalidRefreshTokenError

        user = await self._users.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            await self._revoke_family_and_commit(
                stored.family_id, now, RevocationReason.USER_INACTIVE
            )
            raise InvalidRefreshTokenError

        stored.revoked_at = now
        stored.revocation_reason = RevocationReason.ROTATED
        tokens = await self._issue_tokens(user, family_id=stored.family_id, now=now)
        await self._session.commit()
        return tokens

    async def logout(self, refresh_token: str) -> None:
        stored = await self._refresh_tokens.get_by_hash_for_update(
            hash_refresh_token(refresh_token)
        )
        if stored is not None:
            await self._revoke_family_and_commit(
                stored.family_id, datetime.now(UTC), RevocationReason.LOGOUT
            )

    async def _issue_tokens(self, user: User, family_id: uuid.UUID, now: datetime) -> IssuedTokens:
        refresh_token = generate_refresh_token()
        await self._refresh_tokens.add(
            RefreshToken(
                user_id=user.id,
                family_id=family_id,
                token_hash=hash_refresh_token(refresh_token),
                expires_at=now + self._settings.refresh_token_ttl,
            )
        )
        access_token = create_access_token(user.id, user.role.value, self._settings, now=now)
        return IssuedTokens(access_token=access_token, refresh_token=refresh_token)

    async def _revoke_family_and_commit(
        self, family_id: uuid.UUID, now: datetime, reason: RevocationReason
    ) -> None:
        await self._refresh_tokens.revoke_family(family_id, now, reason)
        await self._session.commit()
