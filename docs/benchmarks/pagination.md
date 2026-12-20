# Offset and keyset pagination compared

How long it takes PostgreSQL to read one page of 50 transactions from an
account with a million of them, depending on how deep the page is:

|   Page | Offset: time | Offset: blocks | Keyset: time | Keyset: blocks |
| -----: | -----------: | -------------: | -----------: | -------------: |
|      1 |      0.02 ms |              4 |      0.02 ms |              4 |
|    100 |      0.54 ms |            142 |      0.03 ms |              5 |
|  1,000 |      5.57 ms |          1,371 |      0.02 ms |              5 |
| 10,000 |     55.56 ms |         13,718 |      0.03 ms |              6 |
| 20,000 |    170.65 ms |         27,451 |      0.02 ms |              5 |

Counting all transactions of the account takes another 44 ms.

## Why

Both queries use the index `(account_id, booked_at DESC, id DESC)`.

- **Offset** has to walk past every skipped row before it returns the first one,
  so the work grows with the page number. Page 20,000 reads 27,451 blocks of
  8 KiB, about 214 MB, to return 50 rows.
- **Keyset** looks up the position of the cursor in the index and reads 50 rows
  from there. The depth makes no difference.

## What follows for this application

- The transaction history uses keyset pagination, and does not show a total
  count ([ADR 0007](../adr/0007-pagination-strategy.md)).
- For the customers table, with about a thousand rows, offset pagination costs
  well under a millisecond. Its page numbers are worth more than the difference.

## How it was measured

PostgreSQL 18.7 in Docker on an Apple M1, with default settings. Times are the
median of 11 runs of `EXPLAIN ANALYZE`, so they leave out the network and the
application. After the first run the data is in memory. With data read from disk,
the number of blocks would matter even more.

To repeat it on the local database (nothing is kept):

```bash
cd backend
uv run python -m scripts.benchmark_pagination
```

The source is in
[`benchmark_pagination.py`](../../backend/scripts/benchmark_pagination.py).
