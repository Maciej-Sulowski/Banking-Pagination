import uuid
from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import RefreshToken, RevocationReason


class RefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, token: RefreshToken) -> None:
        self._session.add(token)
        await self._session.flush()

    async def get_owner_id(self, token_hash: str) -> uuid.UUID | None:
        statement = select(RefreshToken.user_id).where(RefreshToken.token_hash == token_hash)
        return await self._session.scalar(statement)

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        statement = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        return await self._session.scalar(
            # Reads the row again, in case it changed while waiting for the user lock.
            statement.execution_options(populate_existing=True)
        )

    async def revoke_family(
        self, family_id: uuid.UUID, now: datetime, reason: RevocationReason
    ) -> None:
        statement = (
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now, revocation_reason=reason)
        )
        await self._session.execute(statement)

    async def delete_expired_for_user(self, user_id: uuid.UUID, now: datetime) -> None:
        statement = delete(RefreshToken).where(
            RefreshToken.user_id == user_id, RefreshToken.expires_at <= now
        )
        await self._session.execute(statement)
