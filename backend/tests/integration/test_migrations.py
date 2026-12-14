from alembic import command
from alembic.config import Config
from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import AsyncConnection


async def test_models_match_migrations(connection: AsyncConnection, alembic_config: Config) -> None:
    """Fail when a model was changed without generating a migration."""

    def check(sync_connection: Connection) -> None:
        alembic_config.attributes["connection"] = sync_connection
        command.check(alembic_config)

    await connection.run_sync(check)
