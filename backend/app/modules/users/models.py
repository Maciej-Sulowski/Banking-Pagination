import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.core.db import Base


class UserRole(StrEnum):
    CUSTOMER = "customer"
    STAFF = "staff"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # 254 characters is the maximum length of a valid email address (RFC 5321).
    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(
        # Stored as text with a CHECK constraint: adding a role later is a simple
        # migration, unlike altering a native PostgreSQL enum type.
        Enum(
            UserRole,
            name="user_role",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda roles: [role.value for role in roles],
        )
    )
    is_active: Mapped[bool] = mapped_column(default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @validates("email")
    def normalize_email(self, _key: str, email: str) -> str:
        # Normalising before storage keeps the unique constraint case-insensitive.
        return email.strip().lower()

    def __repr__(self) -> str:
        # Leaves out the password hash and personal data, which would otherwise end up in logs.
        return f"User(id={self.id!s}, role={self.role.value})"
