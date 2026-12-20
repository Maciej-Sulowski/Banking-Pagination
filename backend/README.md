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
uv run python -m scripts.seed_demo_data  # create demo data (about 100,000 transactions)
uv run alembic revision --autogenerate -m "add users"    # create a migration
uv run uvicorn app.main:create_app --factory --reload   # http://localhost:8000
uv run ruff check .                      # lint
uv run ruff format .                     # format
uv run mypy .                            # type check
uv run pytest                            # run all tests (requires Docker)
uv run pytest tests/unit                 # run unit tests only
```

The demo data includes a customer, `jane.doe@example.com`, and a staff member,
`staff@example.com`. Both use the password `demo-password`. The script refuses
to run in production.

Interactive API documentation is served at `/docs` (Swagger UI) and `/redoc`
outside of production.

`/health` reports that the process is alive, `/health/ready` that it can also
reach the database.

## Authentication

See [ADR 0006](../docs/adr/0006-authentication-strategy.md) for the design.

| Endpoint                     | Purpose                                                   |
| ---------------------------- | --------------------------------------------------------- |
| `POST /api/v1/auth/login`    | Returns an access token and sets the refresh token cookie |
| `POST /api/v1/auth/refresh`  | Rotates the refresh token and returns a new access token  |
| `POST /api/v1/auth/logout`   | Revokes the session and clears the cookie                 |
| `GET /api/v1/users/me`       | Returns the signed-in user                                |

To call protected endpoints from Swagger UI, sign in with `POST /auth/login`,
copy `access_token` from the response, and paste it into the **Authorize**
dialog.

Login is rate limited per client IP address, and failed attempts are limited
per email and IP address pair and per email address. IPv6 clients are counted by
their /64 network. The limits are set with
`LOGIN_RATE_LIMIT_PER_IP`, `LOGIN_RATE_LIMIT_PER_EMAIL_AND_IP` and
`LOGIN_RATE_LIMIT_PER_EMAIL`.

## Accounts

`GET /api/v1/accounts` returns the signed-in user's accounts. Monetary amounts
are strings, such as `"1234.56"`: a JSON number would be read as a float, which
cannot represent every amount exactly.

## Transaction history

`GET /api/v1/accounts/{account_id}/transactions` returns transactions from the
newest to the oldest, with cursor pagination:

| Parameter       | Meaning                                                      |
| --------------- | ------------------------------------------------------------ |
| `limit`         | Page size, from 1 to 100. The default is 50.                 |
| `cursor`        | `next_cursor` of the previous page                           |
| `direction`     | `incoming` or `outgoing`                                     |
| `booked_from`   | Earliest booking time, inclusive, with a time zone           |
| `booked_before` | Latest booking time, exclusive, with a time zone             |

`next_cursor` is `null` on the last page. Send the same filters with every page.

## Back office

`GET /api/v1/backoffice/customers` is available to staff only. It uses offset
pagination; see [ADR 0007](../docs/adr/0007-pagination-strategy.md) for why.

| Parameter           | Meaning                                                         |
| ------------------- | --------------------------------------------------------------- |
| `page`, `page_size` | Page number from 1, and its size up to 100. The default is 20.  |
| `sort`, `order`     | `full_name`, `email` or `created_at`, and `asc` or `desc`       |
| `status`            | `active` (default), `inactive` or `all`                         |
| `search`            | Part of the name or email address, in any letter case           |

`POST /api/v1/backoffice/customers/{customer_id}/deactivate` blocks a customer's
access at once, including sessions that are already open. Customers are never
deleted, because their financial records must be kept.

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

## HTTP security

Every response carries headers that block content sniffing and framing, and API
responses are never cached. In production, `Strict-Transport-Security` is added.

CORS is off, because the frontend and the API share one origin. To serve them
from different subdomains, list the allowed origins:

```bash
CORS_ALLOWED_ORIGINS='["https://app.example.com"]'
```

A different domain would not work: the refresh token cookie is `SameSite=Strict`.

## Tests

Integration tests start a disposable PostgreSQL container with
[testcontainers](https://testcontainers.com/) and build the schema by running
the real migrations. Each test runs in a transaction that is rolled back at the
end, so tests stay independent without recreating the database.
