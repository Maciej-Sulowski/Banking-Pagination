import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (CheckConstraint("amount <> 0", name="amount_not_zero"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    booked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # In the currency of the account: positive for incoming money, negative for outgoing.
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    counterparty: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(String(200))

    def __repr__(self) -> str:
        return f"Transaction(id={self.id!s}, account_id={self.account_id!s})"


# Matches the order of the transaction history, so the database reads any page straight
# from the index. The id gives transactions booked at the same moment a fixed order.
Index(
    "ix_transactions_account_id_booked_at_id",
    Transaction.account_id,
    Transaction.booked_at.desc(),
    Transaction.id.desc(),
)
