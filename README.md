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

## Development

Git hooks are managed with [pre-commit](https://pre-commit.com/). They run
formatting, linting and basic safety checks (e.g. private keys, large files)
on staged files before each commit.

```bash
uv tool install pre-commit
pre-commit install
(cd frontend && npm ci)   # the ESLint and Prettier hooks use the local packages
```
