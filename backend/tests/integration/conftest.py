import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession
from testcontainers.community.postgres import PostgresContainer

from app.core.config import Settings
from app.core.db import create_engine, get_session
from app.core.security import create_access_token, hash_password
from app.main import create_app
from app.modules.accounts.models import Account
from app.modules.transactions.models import Transaction
from app.modules.users.models import User, UserRole
from app.modules.users.repository import UserRepository
from tests.conftest import TEST_JWT_SECRET_KEY

BACKEND_ROOT = Path(__file__).resolve().parents[2]
POSTGRES_IMAGE = "postgres:18-alpine"  # keep in sync with docker-compose.yml


@pytest.fixture(scope="session")
def postgres() -> Iterator[PostgresContainer]:
    with PostgresContainer(POSTGRES_IMAGE) as container:
        yield container


@pytest.fixture(scope="session")
def settings(postgres: PostgresContainer) -> Settings:
    return Settings(
        # A developer's .env must not influence test results.
        _env_file=None,  # pyright: ignore[reportCallIssue]
        environment="test",
        postgres_host=postgres.get_container_host_ip(),
        postgres_port=int(postgres.get_exposed_port(5432)),
        postgres_user=postgres.username,
        postgres_password=SecretStr(postgres.password),
        postgres_db=postgres.dbname,
        jwt_secret_key=SecretStr(TEST_JWT_SECRET_KEY),
    )


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(toml_file=BACKEND_ROOT / "pyproject.toml")


@pytest.fixture(scope="session")
async def engine(settings: Settings, alembic_config: Config) -> AsyncIterator[AsyncEngine]:
    """Engine connected to a database whose schema was built by the real migrations."""

    def upgrade(connection: Connection) -> None:
        alembic_config.attributes["connection"] = connection
        command.upgrade(alembic_config, "head")

    engine = create_engine(settings)
    async with engine.begin() as connection:
        await connection.run_sync(upgrade)
    yield engine
    await engine.dispose()


@pytest.fixture
async def connection(engine: AsyncEngine) -> AsyncIterator[AsyncConnection]:
    """Connection whose outer transaction is rolled back, so tests do not see each other's data."""
    async with engine.connect() as connection:
        transaction = await connection.begin()
        yield connection
        await transaction.rollback()


@pytest.fixture
async def session(connection: AsyncConnection) -> AsyncIterator[AsyncSession]:
    async with AsyncSession(
        bind=connection,
        expire_on_commit=False,
        # A commit in application code only releases a savepoint, not the outer transaction.
        join_transaction_mode="create_savepoint",
    ) as session:
        yield session


@pytest.fixture
def app(settings: Settings, session: AsyncSession) -> FastAPI:
    """Application that shares the test's session, so requests see data the test created."""
    app = create_app(settings)
    app.dependency_overrides[get_session] = lambda: session
    return app


def bearer(user: User, settings: Settings, **kwargs: datetime) -> dict[str, str]:
    token = create_access_token(user.id, user.role.value, settings, **kwargs)
    return {"Authorization": f"Bearer {token}"}


DEFAULT_PASSWORD = "correct horse battery staple"

type MakeUser = Callable[..., Awaitable[User]]


@pytest.fixture
def make_user(session: AsyncSession) -> MakeUser:
    """Factory for users stored in the test database, with sensible defaults."""

    async def make(
        email: str = "jane.doe@example.com",
        password: str = DEFAULT_PASSWORD,
        role: UserRole = UserRole.CUSTOMER,
        is_active: bool = True,
        full_name: str = "Jane Doe",
    ) -> User:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            role=role,
            is_active=is_active,
        )
        return await UserRepository(session).add(user)

    return make


type MakeAccount = Callable[..., Awaitable[Account]]


@pytest.fixture
def make_account(session: AsyncSession) -> MakeAccount:
    """Factory for accounts stored in the test database, with sensible defaults."""

    async def make(owner: User, **values: object) -> Account:
        account = Account(
            owner_id=owner.id,
            **{
                "name": "Main account",
                "iban": f"GB00TEST{uuid.uuid4().int % 10**14:014d}",
                "currency": "EUR",
                **values,
            },
        )
        session.add(account)
        await session.flush()
        return account

    return make


type AddTransactions = Callable[..., Awaitable[list[Transaction]]]


@pytest.fixture
def add_transactions(session: AsyncSession) -> AddTransactions:
    """Store one transaction for each booking time."""

    async def add(account: Account, *times: datetime, amount: str = "-12.30") -> list[Transaction]:
        transactions = [
            Transaction(
                account_id=account.id,
                booked_at=booked_at,
                amount=Decimal(amount),
                counterparty="Corner Market",
                description="Card payment",
            )
            for booked_at in times
        ]
        session.add_all(transactions)
        await session.flush()
        return transactions

    return add
