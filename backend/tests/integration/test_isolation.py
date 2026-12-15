"""Guards the fixtures themselves: committed data must not leak between tests."""

from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession


@pytest.fixture(scope="module", autouse=True)
async def notes_table(engine: AsyncEngine) -> AsyncIterator[None]:
    async with engine.begin() as connection:
        await connection.execute(text("CREATE TABLE isolation_notes (id int PRIMARY KEY)"))
    yield
    async with engine.begin() as connection:
        await connection.execute(text("DROP TABLE isolation_notes"))


@pytest.mark.parametrize("run", [1, 2])
async def test_committed_rows_are_rolled_back_between_tests(
    session: AsyncSession, run: int
) -> None:
    count = await session.scalar(text("SELECT count(*) FROM isolation_notes"))
    assert count == 0, f"run {run} sees rows from a previous test"

    await session.execute(text("INSERT INTO isolation_notes VALUES (1)"))
    await session.commit()
