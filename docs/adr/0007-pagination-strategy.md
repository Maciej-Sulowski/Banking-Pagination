# 0007. Pagination strategy per use case

- Status: Accepted
- Date: 2026-12-20

## Context

Two views show more data than fits on one page:

- **Transaction history** (customer): a feed ordered by time. New transactions
  appear at the top while the customer scrolls. An account can have tens of
  thousands of them, and nobody asks for "page 37".
- **Customers table** (staff): about a thousand rows that are searched and
  sorted by different columns. Staff want to know how many customers match,
  jump to a page, and send a colleague a link to it.

Offset pagination (`LIMIT 20 OFFSET 40`) has two known problems:

- **Rows shift between pages.** When a row from page 1 disappears, every later
  row moves up by one. The first row of page 2 becomes the last one of page 1,
  and someone going from page 1 to page 2 never sees it. A new row does the
  opposite: one row is shown twice.
- **Deep pages are slow**, because the database reads and throws away all rows
  before the offset.

## Decision

**Transaction history: cursor (keyset) pagination with infinite scroll.** The
cursor holds the `booked_at` and `id` of the last row, and the next page starts
right after it. New rows do not move the following pages, and every page costs
the same, because the index `(account_id, booked_at DESC, id DESC)` leads
straight to it. The client renders only the visible rows (TanStack Virtual).

**Customers table: offset pagination with page numbers.** The page, sorting and
search are kept in the URL. Page numbers and a total count are part of what
staff need, and the table is small enough for deep pages to stay fast.

The shifting of rows is limited, not removed:

- Every sort order ends with `id`. Without a unique last column, PostgreSQL may
  order equal rows differently for each page, even when nothing has changed.
- Customers are deactivated, never deleted. After a deactivation, the frontend
  reloads the current page and drops the following ones from its cache, so the
  row that moved up becomes visible.
- Changes made by another member of staff can still shift rows between two
  requests. For this table that is acceptable: a customer can be found by
  searching, and reloading the page shows the current state.

## Alternatives considered

- **Offset for both views**: simpler, but the history would repeat rows each
  time a transaction arrives, and scrolling would slow down with depth.
- **Cursor for both views**: no jumping to a page and no page numbers. Each
  sort order would need its own cursor format and a matching index.
- **Total count in the history**: would read the whole history of the account
  for every page. The API reads one extra row instead, which is enough to know
  whether there is a next page.
- **A snapshot of the result for each user** (for example a list of IDs in
  Redis): removes shifting completely, but adds state to manage for a problem
  that rarely matters here.

## Consequences

- The API has two page formats: `items` with `next_cursor`, and `items` with
  `total`, `page` and `page_size`.
- The history cannot be sorted by another column without a new index and a new
  cursor format.
- The maximum page number of the customers table is capped, so that a request
  cannot force the database to skip an unlimited number of rows.
- If the number of customers grew to hundreds of thousands, counting and
  searching would need attention first, for example a trigram index.
