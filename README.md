# Banking Pagination Showcase

[![Backend](https://github.com/Maciej-Sulowski/Banking-Pagination/actions/workflows/backend.yml/badge.svg?branch=main)](https://github.com/Maciej-Sulowski/Banking-Pagination/actions/workflows/backend.yml)
[![Frontend](https://github.com/Maciej-Sulowski/Banking-Pagination/actions/workflows/frontend.yml/badge.svg?branch=main)](https://github.com/Maciej-Sulowski/Banking-Pagination/actions/workflows/frontend.yml)
[![Security](https://github.com/Maciej-Sulowski/Banking-Pagination/actions/workflows/security.yml/badge.svg?branch=main)](https://github.com/Maciej-Sulowski/Banking-Pagination/actions/workflows/security.yml)

A small full-stack banking application that uses two kinds of pagination, each
where it suits the people using it. It also covers authentication, testing and
the reasoning behind the main decisions.

| Customer: transaction history | Staff: customers table |
| --- | --- |
| ![Transaction history with filters](docs/images/transaction-history.png) | ![Customers table with page numbers](docs/images/customers-table.png) |
| **Cursor (keyset) pagination** with infinite scroll. Only the visible rows are in the DOM. | **Offset pagination** with page numbers, sorting and search, all kept in the URL. |

## Quick start

With Docker installed, this builds and starts the whole application with demo
data:

```bash
cp .env.example .env
docker compose --profile app up -d --build --wait
```

Open <http://localhost:8080> and sign in with the password `demo-password` as:

- `jane.doe@example.com`, a customer with 50,000 transactions
- `staff@example.com`, a staff member who manages customers

The API documentation is at <http://localhost:8000/docs>. To stop everything
and delete the data, run `docker compose --profile app down --volumes`.

## Two paginations, two problems

**A feed that keeps growing.** With offset pagination, every new transaction
would push a row to the next page, where the customer would see it again. Deep
pages would also get slower. A cursor has neither problem. On an account with a
million transactions, page 20,000 takes 171 ms with offset and 0.02 ms with a
cursor ([benchmark](docs/benchmarks/pagination.md)).

**A table that staff jump around in.** Staff need page numbers, a total count
and sorting by any column, which a cursor cannot offer. The price is that rows
shift: deactivate a customer on page 1, and the first customer of page 2 moves to
page 1, where nobody looks again. So after a deactivation, the frontend reloads
the current page and drops the other cached ones.

[ADR 0007](docs/adr/0007-pagination-strategy.md) describes the choice in full.

## Architecture

```mermaid
flowchart LR
    Browser -->|same origin| nginx
    nginx -->|static files| SPA[React application]
    nginx -->|"/api"| API

    subgraph API[FastAPI modular monolith]
        direction TB
        Router[Router: HTTP] --> Service[Service: business rules]
        Service --> Repository[Repository: SQL]
    end

    Repository --> DB[(PostgreSQL)]
    API -.->|OpenAPI schema| Types[Generated TypeScript types]
    Types -.-> SPA
```

The backend is split by domain: `auth`, `users`, `accounts`, `transactions` and
`backoffice`. The frontend mirrors it with one folder per feature. Types for API
calls are generated from the backend, and CI fails when they are out of date.

| Layer    | Technologies                                                          |
| -------- | --------------------------------------------------------------------- |
| Backend  | Python, FastAPI, Pydantic, SQLAlchemy (async), Alembic, PostgreSQL    |
| Frontend | React, TypeScript, Vite, TanStack Query / Router / Virtual, Tailwind  |
| Testing  | pytest, testcontainers, Vitest, React Testing Library, MSW            |
| Tooling  | uv, ruff, mypy, ESLint, Prettier, Docker, GitHub Actions              |

## Security

- The access token lives for 10 minutes and only in memory. The refresh token is
  in an `HttpOnly`, `SameSite=Strict` cookie and changes on every use. Using an
  old one ends the session ([ADR 0006](docs/adr/0006-authentication-strategy.md)).
- Every account query includes the owner. Someone else's account returns 404,
  the same as one that does not exist.
- Passwords are hashed with Argon2id, and login attempts are rate limited.
- CI scans for secrets, vulnerable code and vulnerable images. Dependencies and
  GitHub Actions are pinned and updated by Dependabot.

## Trade-offs

- **Rate limits are kept in memory**, so each instance of the API counts on its
  own. Running several would need shared storage, such as Redis.
- **Customers can still shift between pages** when a colleague changes something
  at the same moment. For this table that is accepted.
- **Every request reads the user from the database**, although the token already
  names them. In return, deactivating a customer takes effect at once.
- **Customer search reads all customers.** With a thousand of them it does not
  matter; hundreds of thousands would need a trigram index.

## Development

Setup and commands are described in [`backend/`](backend/README.md) and
[`frontend/`](frontend/README.md), and decisions in [`docs/adr`](docs/adr).

Git hooks are managed with [pre-commit](https://pre-commit.com/). They run
formatting, linting and basic safety checks (e.g. private keys, large files)
on staged files before each commit.

```bash
uv tool install pre-commit
pre-commit install
(cd frontend && npm ci)   # the ESLint and Prettier hooks use the local packages
```
