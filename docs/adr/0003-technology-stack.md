# 0003. Technology stack

- Status: Accepted
- Date: 2026-12-10

## Context

The stack should be well suited to an API-driven banking application, widely
used in industry and well documented. The project must stay type-safe end to
end, because mistakes in money-related data are expensive.

## Decision

### Backend

| Concern            | Choice                                         |
| ------------------ | ---------------------------------------------- |
| Language           | Python 3.13                                    |
| Web framework      | FastAPI                                        |
| Validation         | Pydantic v2                                    |
| Database           | PostgreSQL                                     |
| ORM and migrations | SQLAlchemy 2.0 (async, asyncpg driver), Alembic |
| Package manager    | uv                                             |
| Lint and format    | ruff                                           |
| Type checking      | mypy (strict)                                  |
| Testing            | pytest, httpx, testcontainers                  |

FastAPI generates an OpenAPI schema and interactive documentation (Swagger UI)
from type hints. The same schema is used to generate frontend types, so the
API contract has a single source of truth.

PostgreSQL provides row-value comparisons and composite indexes, both used for
keyset pagination, and `NUMERIC` for exact monetary amounts.

### Frontend

| Concern         | Choice                                          |
| --------------- | ----------------------------------------------- |
| Language        | TypeScript (strict)                             |
| UI library      | React                                           |
| Build tool      | Vite                                            |
| Server state    | TanStack Query                                  |
| Routing         | TanStack Router                                 |
| Virtualization  | TanStack Virtual                                |
| Forms           | React Hook Form with Zod                        |
| Styling         | Tailwind CSS with shadcn/ui                     |
| Testing         | Vitest, React Testing Library, MSW              |
| Lint and format | ESLint, Prettier                                |

TanStack Router is chosen for type-safe, schema-validated search params,
because pagination, sorting and filters are kept in the URL.

Vitest is chosen over Jest because it shares Vite's configuration and
transformation pipeline, so TypeScript and ESM work without extra setup.

### Infrastructure

Docker Compose for local development, GitHub Actions for CI/CD, GitHub
Container Registry for images.

## Alternatives considered

- **Django REST Framework**: mature, but synchronous by default and heavier
  than needed for an API-only backend.
- **Poetry or pip-tools**: uv is significantly faster and covers dependency
  locking, virtual environments and Python version management in one tool.
- **flake8, isort and black**: ruff replaces all three with a single, faster
  tool.
- **React Router**: more widespread, but its search params are untyped strings,
  which matters in a project centred on URL-driven pagination.
- **Jest**: requires additional transformers to run TypeScript and ESM in a
  Vite project.
- **Redux or Zustand for server data**: TanStack Query already handles caching,
  deduplication and invalidation of server state; no global client store is
  needed at this stage.

## Consequences

- Types flow from the database models through Pydantic and OpenAPI to the
  React components.
- Async SQLAlchemy requires care with session lifecycle and lazy loading, which
  must be handled explicitly.
- Contributors need Python 3.13, uv, Node.js and Docker installed locally.
