import logging
from collections.abc import AsyncIterator
from typing import Annotated

import pytest
from fastapi import FastAPI, HTTPException, Query
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

from app.core.errors import NotFoundError


class Credentials(BaseModel):
    password: int


@pytest.fixture
def app(app: FastAPI) -> FastAPI:
    """Application extended with routes that fail in a specific way."""

    @app.get("/missing")
    async def missing() -> None:
        raise NotFoundError("Account does not exist.")

    @app.get("/unauthorized")
    async def unauthorized() -> None:
        raise HTTPException(401, headers={"WWW-Authenticate": "Bearer"})

    @app.get("/crash")
    async def crash() -> None:
        raise RuntimeError("secret internal state")

    @app.get("/items")
    async def items(limit: Annotated[int, Query(le=100)]) -> int:
        return limit

    @app.post("/login")
    async def login(credentials: Credentials) -> None: ...

    return app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    # The server re-raises unexpected errors after responding; here only the response matters.
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_app_error_is_returned_as_problem_details(client: AsyncClient) -> None:
    response = await client.get("/missing")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {
        "type": "urn:problem:not-found",
        "title": "Resource not found",
        "status": 404,
        "detail": "Account does not exist.",
        "instance": "/missing",
    }


async def test_unknown_route_is_returned_as_problem_details(client: AsyncClient) -> None:
    response = await client.get("/does-not-exist")

    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "Not Found",
        "status": 404,
        "instance": "/does-not-exist",
    }


async def test_http_exception_headers_are_preserved(client: AsyncClient) -> None:
    response = await client.get("/unauthorized")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


async def test_validation_error_lists_invalid_fields(client: AsyncClient) -> None:
    response = await client.get("/items", params={"limit": 101})

    assert response.status_code == 422
    assert response.json()["errors"] == [
        {"field": "query.limit", "message": "Input should be less than or equal to 100"}
    ]


async def test_validation_error_does_not_echo_rejected_input(client: AsyncClient) -> None:
    response = await client.post("/login", json={"password": "hunter2"})

    assert response.status_code == 422
    assert "hunter2" not in response.text


async def test_unexpected_error_is_logged_but_not_exposed(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        response = await client.get("/crash")

    assert response.status_code == 500
    assert response.headers["content-type"] == "application/problem+json"
    assert "secret internal state" not in response.text
    assert "secret internal state" in caplog.text


async def test_openapi_documents_errors_as_problem_details(client: AsyncClient) -> None:
    schema = (await client.get("/openapi.json")).json()

    responses = schema["paths"]["/items"]["get"]["responses"]
    assert responses["default"]["content"] == {
        "application/problem+json": {"schema": {"$ref": "#/components/schemas/ProblemDetails"}}
    }
    assert "422" not in responses
