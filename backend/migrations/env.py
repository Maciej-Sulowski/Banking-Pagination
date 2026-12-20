import asyncio

from alembic import context
from sqlalchemy import Connection

from app.core.config import get_settings
from app.core.db import Base, create_engine
from app.modules.accounts import models as _accounts_models  # noqa: F401
from app.modules.auth import models as _auth_models  # noqa: F401
from app.modules.transactions import models as _transactions_models  # noqa: F401
from app.modules.users import models as _users_models  # noqa: F401

# Every module's models are imported above, so that autogenerate can see their tables.
target_metadata = Base.metadata


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_with_new_engine() -> None:
    engine = create_engine(get_settings())
    async with engine.connect() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline mode is not supported; run migrations against a live database.")

# Callers such as tests can pass their own connection instead of using the settings.
provided_connection: Connection | None = context.config.attributes.get("connection")
if provided_connection is not None:
    run_migrations(provided_connection)
else:
    asyncio.run(run_with_new_engine())
