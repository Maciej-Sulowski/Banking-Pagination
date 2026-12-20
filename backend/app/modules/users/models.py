import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.core.db import Base
from app.modules.users.email import EMAIL_MAX_LENGTH, normalize_email


class UserRole(StrEnum):
    CUSTOMER = "customer"
    STAFF = "staff"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        # The database enforces the normalised form too, so rows written without
        # the ORM cannot break case-insensitive uniqueness or login lookups.
        CheckConstraint(r"email = lower(email) AND email !~ '\s'", name="email_normalized"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(EMAIL_MAX_LENGTH), unique=True)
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
    def validate_email(self, _key: str, email: str) -> str:
        # Normalising before storage keeps the unique constraint case-insensitive.
        return normalize_email(email)

    def __repr__(self) -> str:
        # Leaves out the password hash and personal data, which would otherwise end up in logs.
        return f"User(id={self.id!s}, role={self.role.value})"
