import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User, UserRole
from app.modules.users.repository import UserRepository


def build_user(email: str = "jane.doe@example.com", role: UserRole = UserRole.CUSTOMER) -> User:
    return User(email=email, full_name="Jane Doe", password_hash="not-a-real-hash", role=role)


async def test_email_is_normalized_and_found_case_insensitively(session: AsyncSession) -> None:
    repository = UserRepository(session)
    user = await repository.add(build_user(email="  Jane.Doe@Example.COM "))

    assert user.email == "jane.doe@example.com"
    assert await repository.get_by_email("JANE.DOE@example.com") is user


async def test_new_user_is_active_by_default(session: AsyncSession) -> None:
    user = await UserRepository(session).add(build_user())
    await session.refresh(user)

    assert user.is_active is True
    assert user.created_at.tzinfo is not None


async def test_email_must_be_unique_regardless_of_case(session: AsyncSession) -> None:
    repository = UserRepository(session)
    await repository.add(build_user(email="jane.doe@example.com"))

    with pytest.raises(IntegrityError):
        await repository.add(build_user(email="JANE.DOE@example.com"))


async def test_database_rejects_unknown_role(session: AsyncSession) -> None:
    with pytest.raises(IntegrityError, match="ck_users_user_role"):
        await session.execute(
            text(
                "INSERT INTO users (id, email, full_name, password_hash, role) "
                "VALUES (gen_random_uuid(), 'x@example.com', 'X', 'hash', 'admin')"
            )
        )


@pytest.mark.parametrize(
    "email", ["Jane.Doe@example.com", " jane@example.com", "jane@example.com\t"]
)
async def test_database_rejects_email_that_is_not_normalized(
    session: AsyncSession, email: str
) -> None:
    # Guards rows written without the ORM, e.g. by a data migration or a seed script.
    with pytest.raises(IntegrityError, match="ck_users_email_normalized"):
        await session.execute(
            text(
                "INSERT INTO users (id, email, full_name, password_hash, role) "
                "VALUES (gen_random_uuid(), :email, 'X', 'hash', 'customer')"
            ),
            {"email": email},
        )


def test_repr_does_not_expose_personal_data() -> None:
    user = build_user()

    assert "jane" not in repr(user)
    assert "hash" not in repr(user)
