# 0002. Modular monolith in a monorepo

- Status: Accepted
- Date: 2026-12-10

## Context

The application starts small (authentication, accounts, transaction history
and a back-office customers view) but is expected to grow, for example with
transfers or an audit log. It is developed and deployed by a single developer.
The frontend and backend share an API contract that changes often in the early
stages.

## Decision

**Repository layout: a monorepo** containing `backend/`, `frontend/` and
`docs/` at the top level.

**Backend: a modular monolith.** One deployable FastAPI application, split by
business domain rather than by technical layer:

```
backend/app/
  core/       configuration, database, security, error handling
  shared/     cross-cutting building blocks (e.g. pagination)
  modules/
    auth/
    users/
    accounts/
    transactions/
    backoffice/
```

Inside each module, code is layered as **router → service → repository**:

- the router handles HTTP only (validation, status codes, serialization),
- the service holds business rules and knows nothing about HTTP,
- the repository is the only layer that talks to the database.

Modules communicate through each other's services, never by reaching into
another module's repository or models.

**Frontend: feature-based structure** mirroring the backend domains:

```
frontend/src/
  app/        providers and routing
  features/   auth, accounts, transactions, backoffice-customers
  shared/     UI components, utilities, API client
```

## Alternatives considered

- **Microservices**: independent deployment and scaling are not needed at this
  size, while network calls, distributed transactions and operational overhead
  would dominate the work.
- **Layer-first structure** (`routers/`, `models/`, `services/` at the top
  level): simple at first, but a single feature ends up spread across the whole
  tree and module boundaries erode.
- **Separate repositories for frontend and backend**: every API change would
  require coordinated pull requests in two places, and CI and tooling would be
  duplicated.

## Consequences

- A feature change, including an API contract change, can land in a single
  atomic commit.
- Module boundaries keep the codebase navigable as it grows and leave the door
  open to extracting a module into a service later, if ever needed.
- Layering adds some boilerplate for very simple endpoints; we accept it for
  consistency and testability (services can be unit-tested without HTTP).
- CI must use path filters so that a frontend-only change does not run the
  backend pipeline and vice versa.
