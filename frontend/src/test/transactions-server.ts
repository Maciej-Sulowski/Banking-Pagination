import { http, HttpResponse } from "msw";

import type { Transaction } from "@/features/transactions/api";

import { server } from "./server";

/** Build transactions numbered from the newest one, an hour apart. */
export function buildTransactions(count: number): Transaction[] {
  return Array.from({ length: count }, (_, index) => ({
    id: `transaction-${String(index + 1)}`,
    booked_at: new Date(Date.UTC(2026, 4, 1, 12) - index * 3_600_000).toISOString(),
    amount: index % 2 === 0 ? "-12.30" : "2500.00",
    counterparty: `Shop ${String(index + 1)}`,
    description: "Card payment",
  }));
}

/** Serve the transactions in pages, and return the query string of every request. */
export function mockTransactions(transactions: Transaction[]) {
  const requests: Record<string, string>[] = [];
  server.use(
    http.get("/api/v1/accounts/:accountId/transactions", ({ request }) => {
      const params = new URL(request.url).searchParams;
      requests.push(Object.fromEntries(params));
      const start = Number(params.get("cursor")?.replace("after-", "") ?? 0);
      const end = start + 50;
      return HttpResponse.json({
        items: transactions.slice(start, end),
        next_cursor: end < transactions.length ? `after-${String(end)}` : null,
      });
    }),
  );
  return requests;
}
