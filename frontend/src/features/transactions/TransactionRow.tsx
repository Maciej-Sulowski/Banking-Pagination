import { formatDateTime, formatMoney } from "@/shared/lib/format";

import type { Transaction } from "./api";

interface TransactionRowProps {
  transaction: Transaction;
  currency: string;
}

export function TransactionRow({ transaction, currency }: TransactionRowProps) {
  const incoming = !transaction.amount.startsWith("-");

  return (
    <div className="flex items-center justify-between gap-4 border-b py-3">
      <div className="min-w-0">
        <p className="truncate font-medium">{transaction.counterparty}</p>
        <p className="truncate text-sm text-muted-foreground">
          {transaction.description} ·{" "}
          <time dateTime={transaction.booked_at}>{formatDateTime(transaction.booked_at)}</time>
        </p>
      </div>
      <p className={incoming ? "text-emerald-700 tabular-nums" : "tabular-nums"}>
        {incoming && "+"}
        {formatMoney(transaction.amount, currency)}
      </p>
    </div>
  );
}
