import { useSuspenseInfiniteQuery } from "@tanstack/react-query";
import { useWindowVirtualizer } from "@tanstack/react-virtual";
import { useCallback, useEffect, useMemo, useState } from "react";

import { Button } from "@/shared/ui/button";

import { transactionsQuery } from "./api";
import type { TransactionFilters } from "./filters";
import { TransactionRow } from "./TransactionRow";

/** How many rows before the end the next page is requested, so that scrolling stays smooth. */
const PREFETCH_ROWS = 15;

interface TransactionHistoryProps {
  accountId: string;
  currency: string;
  filters: TransactionFilters;
}

/** Infinite list that keeps only the rows near the viewport in the DOM. */
export function TransactionHistory({ accountId, currency, filters }: TransactionHistoryProps) {
  const { data, fetchNextPage, hasNextPage, isFetchingNextPage, isFetchNextPageError } =
    useSuspenseInfiniteQuery(transactionsQuery(accountId, filters));
  // Memoized, because scrolling renders this component many times per second.
  const transactions = useMemo(() => data.pages.flatMap((page) => page.items), [data]);

  // The window scrolls, so the virtualizer has to know how far down the list starts.
  const [listOffset, setListOffset] = useState(0);
  const listRef = useCallback((list: HTMLUListElement | null) => {
    if (list) {
      setListOffset(list.getBoundingClientRect().top + window.scrollY);
    }
  }, []);

  const virtualizer = useWindowVirtualizer({
    count: transactions.length,
    estimateSize: () => 69,
    overscan: 10,
    scrollMargin: listOffset,
    getItemKey: (index) => transactions[index]?.id ?? index,
  });
  const rows = virtualizer.getVirtualItems();

  const lastVisibleIndex = rows.at(-1)?.index ?? 0;
  // After an error the user decides when to retry. Doing it here would loop.
  const shouldFetch =
    lastVisibleIndex >= transactions.length - PREFETCH_ROWS &&
    hasNextPage &&
    !isFetchingNextPage &&
    !isFetchNextPageError;
  useEffect(() => {
    if (shouldFetch) {
      void fetchNextPage();
    }
  }, [shouldFetch, fetchNextPage]);

  if (transactions.length === 0) {
    return <p className="text-muted-foreground">No transactions found.</p>;
  }

  return (
    <>
      <ul
        ref={listRef}
        aria-label="Transactions"
        className="relative"
        style={{ height: virtualizer.getTotalSize() }}
      >
        {rows.map((row) => {
          const transaction = transactions[row.index];
          return (
            transaction && (
              <li
                key={row.key}
                ref={virtualizer.measureElement}
                data-index={row.index}
                // Screen readers cannot count the rows that are not in the DOM.
                aria-posinset={row.index + 1}
                aria-setsize={hasNextPage ? -1 : transactions.length}
                className="absolute inset-x-0 top-0"
                style={{ transform: `translateY(${String(row.start - listOffset)}px)` }}
              >
                <TransactionRow transaction={transaction} currency={currency} />
              </li>
            )
          );
        })}
      </ul>
      {isFetchNextPageError ? (
        <div role="alert" className="flex items-center justify-center gap-4 py-6">
          <p>Loading more transactions failed.</p>
          <Button variant="outline" size="sm" onClick={() => void fetchNextPage()}>
            Try again
          </Button>
        </div>
      ) : (
        <p role="status" className="py-6 text-center text-sm text-muted-foreground">
          {hasNextPage ? "Loading more transactions…" : "No more transactions."}
        </p>
      )}
    </>
  );
}
