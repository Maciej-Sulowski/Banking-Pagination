"""Fill a local database with demo data: python -m scripts.seed_demo_data

The data is generated from a fixed seed, so every run creates the same customers and amounts.
"""

import asyncio
import random
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, NamedTuple

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import create_engine, create_session_factory
from app.core.security import hash_password
from app.modules.accounts.models import Account
from app.modules.transactions.models import Transaction
from app.modules.users.models import User, UserRole

DEMO_PASSWORD = "demo-password"  # noqa: S105 - published in the README, never used in production
CUSTOMER_EMAIL = "jane.doe@example.com"
STAFF_EMAIL = "staff@example.com"

HISTORY_LENGTH = timedelta(days=3 * 365)

type Row = dict[str, Any]

FIRST_NAMES = [
    "Adam",
    "Alice",
    "Amelia",
    "Anna",
    "Arthur",
    "Ben",
    "Carla",
    "Charlotte",
    "Clara",
    "Daniel",
    "David",
    "Elena",
    "Emily",
    "Emma",
    "Erik",
    "Ewa",
    "Felix",
    "Freya",
    "George",
    "Grace",
    "Hanna",
    "Henry",
    "Hugo",
    "Ida",
    "Igor",
    "Isla",
    "Jakub",
    "James",
    "Julia",
    "Karol",
    "Laura",
    "Leo",
    "Lena",
    "Lucas",
    "Maria",
    "Marek",
    "Maya",
    "Mia",
    "Nadia",
    "Nina",
    "Noah",
    "Nora",
    "Olga",
    "Oliver",
    "Oscar",
    "Paula",
    "Peter",
    "Sara",
    "Sofia",
    "Thomas",
]
LAST_NAMES = [
    "Adams",
    "Bailey",
    "Baker",
    "Berg",
    "Bianchi",
    "Brown",
    "Clark",
    "Cooper",
    "Costa",
    "Davies",
    "Dubois",
    "Evans",
    "Fischer",
    "Fisher",
    "Garcia",
    "Green",
    "Hall",
    "Hansen",
    "Harris",
    "Hughes",
    "Jansen",
    "Johnson",
    "Jones",
    "King",
    "Klein",
    "Kovacs",
    "Larsen",
    "Lewis",
    "Lopez",
    "Martin",
    "Meyer",
    "Moore",
    "Moreau",
    "Morris",
    "Murphy",
    "Nilsen",
    "Novak",
    "Nowak",
    "Parker",
    "Price",
    "Reed",
    "Romano",
    "Rossi",
    "Schmidt",
    "Scott",
    "Silva",
    "Taylor",
    "Turner",
    "Walker",
    "Weber",
    "Wilson",
    "Wood",
    "Wright",
    "Young",
    "Zielinski",
]


class Kind(NamedTuple):
    counterparty: str
    description: str
    lowest: int
    highest: int


INCOMING = [
    Kind("Northwind Ltd", "Salary", 2200, 4800),
    Kind("Tax Office", "Tax refund", 50, 900),
    Kind("Alex Morgan", "Transfer received", 10, 400),
]
OUTGOING = [
    Kind("Corner Market", "Card payment", 3, 120),
    Kind("City Transport", "Monthly ticket", 20, 60),
    Kind("Green Energy", "Electricity bill", 40, 180),
    Kind("Riverside Homes", "Rent", 700, 1400),
    Kind("Blue Cafe", "Card payment", 2, 25),
    Kind("Streamly", "Subscription", 8, 20),
    Kind("Page & Pen Books", "Online purchase", 8, 90),
    Kind("Cash machine", "Cash withdrawal", 20, 300),
]


class DemoDataGenerator:
    def __init__(self, now: datetime) -> None:
        self._now = now
        self._random = random.Random(2026)  # noqa: S311 - reproducible data, not security

    def new_id(self) -> uuid.UUID:
        return uuid.UUID(int=self._random.getrandbits(128), version=4)

    def users(self, count: int) -> list[Row]:
        """Return the two demo users, followed by `count` other customers."""
        # One shared hash: hashing the same password for each user would take minutes.
        password_hash = hash_password(DEMO_PASSWORD)
        names = [f"{first} {last}" for first in FIRST_NAMES for last in LAST_NAMES]
        customers = [
            (f"{name.replace(' ', '.').lower()}@example.com", name, UserRole.CUSTOMER)
            for name in self._random.sample(names, count)
        ]
        return [
            {
                "id": self.new_id(),
                "email": email,
                "full_name": full_name,
                "password_hash": password_hash,
                "role": role,
                "created_at": self._now - self._random.uniform(0.1, 1) * HISTORY_LENGTH,
            }
            for email, full_name, role in [
                (CUSTOMER_EMAIL, "Jane Doe", UserRole.CUSTOMER),
                (STAFF_EMAIL, "Sam Taylor", UserRole.STAFF),
                *customers,
            ]
        ]

    def account(self, owner: Row, name: str, currency: str = "EUR") -> Row:
        return {
            "id": self.new_id(),
            "owner_id": owner["id"],
            "name": name,
            "iban": self._iban(),
            "currency": currency,
            "balance": Decimal(0),
            "created_at": owner["created_at"],
        }

    def transactions(self, account: Row, count: int) -> list[Row]:
        """Return a history ordered from oldest to newest, and set the account's balance."""
        times = sorted(self._now - self._random.random() * HISTORY_LENGTH for _ in range(count))
        rows: list[Row] = []
        for index, booked_at in enumerate(times):
            # Banks book payments in batches, so some share the exact same time. Cursor
            # pagination has to handle such ties.
            if index and self._random.random() < 0.2:
                booked_at = times[index] = times[index - 1]
            incoming = account["balance"] < 1500 or self._random.random() < 0.1
            kind = self._random.choice(INCOMING if incoming else OUTGOING)
            cents = self._random.randint(kind.lowest * 100, kind.highest * 100)
            amount = Decimal(cents if incoming else -cents) / 100
            account["balance"] += amount
            rows.append(
                {
                    "id": self.new_id(),
                    "account_id": account["id"],
                    "booked_at": booked_at,
                    "amount": amount,
                    "counterparty": kind.counterparty,
                    "description": kind.description,
                }
            )
        return rows

    def _iban(self) -> str:
        number = f"DEMO{self._random.randrange(10**14):014d}"
        # Check digits as defined in ISO 7064: letters become numbers, A = 10 to Z = 35.
        digits = "".join(str(int(character, 36)) for character in f"{number}GB00")
        return f"GB{98 - int(digits) % 97:02d}{number}"


async def seed(
    session: AsyncSession, *, customers: int = 1000, main_account_transactions: int = 50_000
) -> bool:
    """Create the demo data. Returns False when it already exists."""
    if await session.scalar(select(User.id).where(User.email == CUSTOMER_EMAIL)):
        return False

    generator = DemoDataGenerator(datetime.now(UTC))
    users = generator.users(customers)
    jane, _staff, *others = users

    main = generator.account(jane, "Main account")
    savings = generator.account(jane, "Savings")
    empty = generator.account(jane, "Travel", currency="USD")
    accounts = [main, savings, empty]
    transactions = generator.transactions(main, main_account_transactions)
    transactions += generator.transactions(savings, 200)
    for customer in others:
        account = generator.account(customer, "Main account")
        accounts.append(account)
        transactions += generator.transactions(account, 50)

    await session.execute(insert(User), users)
    await session.execute(insert(Account), accounts)
    await session.execute(insert(Transaction), transactions)
    await session.commit()
    return True


async def main() -> None:
    settings = get_settings()
    if settings.environment == "production":
        raise SystemExit("Refusing to create users with a public password in production.")

    engine = create_engine(settings)
    async with create_session_factory(engine)() as session:
        created = await seed(session)
    await engine.dispose()
    print("Demo data created." if created else "Demo data already exists, nothing to do.")


if __name__ == "__main__":
    asyncio.run(main())
