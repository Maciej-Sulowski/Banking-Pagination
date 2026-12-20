# Banking Pagination Showcase

A small full-stack banking application built to demonstrate production-grade
pagination, authentication and architecture decisions.

> Work in progress.

## What it demonstrates

- **Cursor (keyset) pagination** with infinite scroll and list virtualization
  for a customer's transaction history.
- **Offset pagination** with page numbers for a back-office customers table.
- **Authentication** with short-lived JWT access tokens and rotating refresh
  tokens stored in `HttpOnly` cookies, plus role-based access control.
- Documented architecture decisions in [`docs/adr`](docs/adr).

## Tech stack

| Layer    | Technologies                                                        |
| -------- | ------------------------------------------------------------------- |
| Backend  | Python, FastAPI, Pydantic, SQLAlchemy (async), Alembic, PostgreSQL  |
| Frontend | React, TypeScript, Vite, TanStack Query / Router / Virtual          |
| Testing  | pytest, testcontainers, Vitest, React Testing Library, MSW          |
| Tooling  | uv, ruff, mypy, ESLint, Prettier, Docker, GitHub Actions            |

## Project structure

```
backend/    FastAPI application
frontend/   React application
docs/adr/   Architecture Decision Records
```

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

## Development

Git hooks are managed with [pre-commit](https://pre-commit.com/). They run
formatting, linting and basic safety checks (e.g. private keys, large files)
on staged files before each commit.

```bash
uv tool install pre-commit
pre-commit install
(cd frontend && npm ci)   # the ESLint and Prettier hooks use the local packages
```
