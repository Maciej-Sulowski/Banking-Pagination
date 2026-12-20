# Backend

FastAPI application. See [ADR 0002](../docs/adr/0002-modular-monolith-in-a-monorepo.md)
for the module layout.

## Requirements

- [uv](https://docs.astral.sh/uv/) (installs the pinned Python version automatically)
- Docker, for the local PostgreSQL database

## Configuration

Settings are read from environment variables or the `.env` file in the
repository root. Database credentials have no defaults, so the application
refuses to start without them. `ENVIRONMENT` defaults to `production`, the
strictest mode; `.env.example` sets it to `local`.

```bash
cp ../.env.example ../.env
docker compose up -d --wait              # start PostgreSQL on localhost:5434
```

## Commands

```bash
uv sync                                  # install dependencies
uv run alembic upgrade head              # apply migrations
uv run alembic revision --autogenerate -m "add users"    # create a migration
uv run uvicorn app.main:create_app --factory --reload   # http://localhost:8000
uv run ruff check .                      # lint
uv run ruff format .                     # format
uv run mypy .                            # type check
uv run pytest                            # run all tests (requires Docker)
uv run pytest tests/unit                 # run unit tests only
```

Interactive API documentation is served at `/docs` (Swagger UI) and `/redoc`
outside of production.

`/health` reports that the process is alive, `/health/ready` that it can also
reach the database.

## Errors

Every error response uses the [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)
format with the `application/problem+json` media type:

```json
{
  "type": "urn:problem:validation-error",
  "title": "Validation error",
  "status": 422,
  "detail": "The request is invalid.",
  "instance": "/api/v1/transactions",
  "errors": [
    { "field": "query.limit", "message": "Input should be less than or equal to 100" }
  ]
}
```

Services raise subclasses of `AppError` and stay unaware of HTTP.

## Tests

Integration tests start a disposable PostgreSQL container with
[testcontainers](https://testcontainers.com/) and build the schema by running
the real migrations. Each test runs in a transaction that is rolled back at the
end, so tests stay independent without recreating the database.
