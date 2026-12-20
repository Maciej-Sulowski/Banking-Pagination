import { infiniteQueryOptions } from "@tanstack/react-query";

import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema.gen";
import { unwrap } from "@/shared/api/unwrap";

import { toApiParams, type TransactionFilters } from "./filters";

export type Transaction = components["schemas"]["TransactionRead"];

export function transactionsQuery(accountId: string, filters: TransactionFilters) {
  return infiniteQueryOptions({
    queryKey: ["accounts", accountId, "transactions", filters],
    queryFn: ({ pageParam, signal }) =>
      unwrap(
        apiClient.GET("/api/v1/accounts/{account_id}/transactions", {
          params: {
            path: { account_id: accountId },
            query: { ...toApiParams(filters), ...(pageParam && { cursor: pageParam }) },
          },
          signal,
        }),
      ),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor,
    // Refreshing an infinite query requests every loaded page again, one by one. After a
    // long scroll, returning to the browser tab would trigger hundreds of requests.
    staleTime: Infinity,
    // New transactions show up when the page is opened again after a while.
    gcTime: 60_000,
  });
}
