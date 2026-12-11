# Backend

FastAPI application. See [ADR 0002](../docs/adr/0002-modular-monolith-in-a-monorepo.md)
for the module layout.

## Requirements

- [uv](https://docs.astral.sh/uv/) (installs the pinned Python version automatically)

## Commands

```bash
uv sync                                  # install dependencies
uv run uvicorn app.main:app --reload     # run the dev server on http://localhost:8000
uv run ruff check .                      # lint
uv run ruff format .                     # format
uv run mypy .                            # type check
uv run pytest                            # run tests
```

Interactive API documentation is served at `/docs` (Swagger UI) and `/redoc`
outside of production.
