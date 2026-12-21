import { formatIban, formatMoney } from "@/shared/lib/format";
import { Card, CardContent } from "@/shared/ui/card";

import type { Account } from "./api";

export function AccountList({ accounts }: { accounts: Account[] }) {
  if (accounts.length === 0) {
    return <p className="text-muted-foreground">You have no accounts yet.</p>;
  }

  return (
    <ul className="grid gap-4 sm:grid-cols-2">
      {accounts.map((account) => (
        <li key={account.id}>
          <Card>
            <CardContent className="grid gap-1">
              <h2 className="font-medium">{account.name}</h2>
              <p className="text-sm text-muted-foreground">{formatIban(account.iban)}</p>
              <p className="mt-2 text-2xl font-semibold tabular-nums">
                {formatMoney(account.balance, account.currency)}
              </p>
            </CardContent>
          </Card>
        </li>
      ))}
    </ul>
  );
}
