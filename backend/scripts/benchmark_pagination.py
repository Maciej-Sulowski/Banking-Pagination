"""Compare offset and keyset pagination: python -m scripts.benchmark_pagination

Adds an account with a million transactions, measures both queries at growing depths and
prints a Markdown table. Everything runs in one transaction that is rolled back at the end.
"""

import asyncio
import uuid
from statistics import median
from typing import Any, NamedTuple

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import get_settings
from app.core.db import create_engine

ROWS = 1_000_000
PAGE_SIZE = 50
PAGES = [1, 100, 1_000, 10_000, 20_000]
RUNS = 11

INSERT_USER = """
INSERT INTO users (id, email, full_name, password_hash, role)
VALUES (:user_id, :email, 'Benchmark', 'not-a-hash', 'customer')
"""
INSERT_ACCOUNT = """
INSERT INTO accounts (id, owner_id, name, iban, currency)
VALUES (:account_id, :user_id, 'Benchmark', :iban, 'EUR')
"""
# One transaction a minute, and every fifth one shares its time with the one before.
INSERT_TRANSACTIONS = """
INSERT INTO transactions (id, account_id, booked_at, amount, counterparty, description)
SELECT gen_random_uuid(), :account_id,
       timestamptz '2026-01-01' - (:rows - n + (n % 5 = 0)::int) * interval '1 minute',
       -1, 'Corner Market', 'Card payment'
FROM generate_series(1, :rows) AS n
"""

PAGE = """
SELECT * FROM transactions WHERE account_id = :account_id {condition}
ORDER BY booked_at DESC, id DESC LIMIT :limit {offset}
"""
OFFSET_PAGE = PAGE.format(condition="", offset="OFFSET :offset")
KEYSET_PAGE = PAGE.format(condition="AND (booked_at, id) < (:booked_at, :id)", offset="")
COUNT = "SELECT count(*) FROM transactions WHERE account_id = :account_id"


class Measurement(NamedTuple):
    milliseconds: float
    blocks: int

    def __str__(self) -> str:
        return f"{self.milliseconds:,.2f} ms | {self.blocks:,}"


async def measure(connection: AsyncConnection, query: str, **params: Any) -> Measurement:
    """Return the median execution time, and the number of 8 KiB blocks read."""
    runs = []
    for _ in range(RUNS):
        explain = text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query}")
        plan = (await connection.execute(explain, params)).scalar_one()[0]
        blocks = plan["Plan"]["Shared Hit Blocks"] + plan["Plan"]["Shared Read Blocks"]
        runs.append(Measurement(plan["Execution Time"], blocks))
    return Measurement(median(run.milliseconds for run in runs), runs[-1].blocks)


async def run(connection: AsyncConnection) -> None:
    user_id, account_id = uuid.uuid4(), uuid.uuid4()
    await connection.execute(
        text(INSERT_USER), {"user_id": user_id, "email": f"{user_id}@example.com"}
    )
    await connection.execute(
        text(INSERT_ACCOUNT),
        {
            "account_id": account_id,
            "user_id": user_id,
            "iban": f"GB00TEST{user_id.int % 10**14:014d}",
        },
    )
    await connection.execute(text(INSERT_TRANSACTIONS), {"account_id": account_id, "rows": ROWS})
    await connection.execute(text("ANALYZE transactions"))

    print("| Page | Offset: time | blocks | Keyset: time | blocks |")
    print("| ---: | ---: | ---: | ---: | ---: |")
    for page in PAGES:
        offset = (page - 1) * PAGE_SIZE
        by_offset = await measure(
            connection, OFFSET_PAGE, account_id=account_id, limit=PAGE_SIZE, offset=offset
        )
        if page == 1:
            # The first page has no cursor, so both strategies send the same query.
            by_keyset = by_offset
        else:
            last_row = await connection.execute(
                text(OFFSET_PAGE), {"account_id": account_id, "limit": 1, "offset": offset - 1}
            )
            cursor = last_row.one()
            by_keyset = await measure(
                connection,
                KEYSET_PAGE,
                account_id=account_id,
                limit=PAGE_SIZE,
                booked_at=cursor.booked_at,
                id=cursor.id,
            )
        print(f"| {page:,} | {by_offset} | {by_keyset} |")

    print(f"\nCounting all rows: {(await measure(connection, COUNT, account_id=account_id))}")


async def main() -> None:
    settings = get_settings()
    if settings.environment == "production":
        raise SystemExit("Refusing to add a million rows to a production database.")

    engine = create_engine(settings)
    async with engine.connect() as connection:
        try:
            await run(connection)
        finally:
            await connection.rollback()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
