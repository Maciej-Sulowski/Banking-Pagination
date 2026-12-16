import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class RevocationReason(StrEnum):
    ROTATED = "rotated"
    LOGOUT = "logout"
    REUSE_DETECTED = "reuse_detected"
    USER_INACTIVE = "user_inactive"


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # All tokens issued from one login share a family, so reuse of any of them
    # can revoke the whole chain.
    family_id: Mapped[uuid.UUID] = mapped_column(index=True)
    # SHA-256 of the token; the token itself is never stored.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Only a token revoked by rotation signals theft when it comes back.
    revocation_reason: Mapped[RevocationReason | None] = mapped_column(
        Enum(
            RevocationReason,
            name="revocation_reason",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda reasons: [reason.value for reason in reasons],
        )
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self) -> str:
        return f"RefreshToken(id={self.id!s}, family_id={self.family_id!s})"
