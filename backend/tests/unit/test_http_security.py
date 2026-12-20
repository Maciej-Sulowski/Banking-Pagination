from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.core.config import Environment, Settings
from app.main import create_app
from tests.conftest import make_settings

ORIGIN = "https://app.example.com"


@asynccontextmanager
async def client_for(settings: Settings) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=create_app(settings))
    async with AsyncClient(transport=transport, base_url="https://test") as client:
        yield client


def settings_with(
    environment: Environment = "test", cors_allowed_origins: tuple[str, ...] = ()
) -> Settings:
    settings = make_settings(environment)
    return settings.model_copy(update={"cors_allowed_origins": list(cors_allowed_origins)})


# An error response and a missing page: both must be covered too.
@pytest.mark.parametrize("path", ["/health", "/api/v1/users/me", "/api/v1/missing"])
async def test_every_response_has_security_headers(client: AsyncClient, path: str) -> None:
    response = await client.get(path)

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"


async def test_api_responses_are_never_cached(client: AsyncClient) -> None:
    response = await client.get("/api/v1/users/me")

    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-security-policy"].startswith("default-src 'none'")


async def test_api_docs_can_load_their_scripts(client: AsyncClient) -> None:
    response = await client.get("/docs")

    assert response.status_code == 200
    assert "content-security-policy" not in response.headers


@pytest.mark.parametrize(("environment", "expected"), [("production", True), ("local", False)])
async def test_hsts_is_sent_only_in_production(environment: Environment, expected: bool) -> None:
    async with client_for(settings_with(environment)) as client:
        response = await client.get("/health")

    assert ("strict-transport-security" in response.headers) is expected


async def preflight(client: AsyncClient, origin: str, method: str = "POST") -> dict[str, str]:
    response = await client.options(
        "/api/v1/auth/login",
        headers={"Origin": origin, "Access-Control-Request-Method": method},
    )
    return {k: v for k, v in response.headers.items() if k.startswith("access-control")}


async def test_cors_is_off_by_default(client: AsyncClient) -> None:
    assert await preflight(client, ORIGIN) == {}


async def test_only_listed_origins_are_allowed() -> None:
    async with client_for(settings_with(cors_allowed_origins=(ORIGIN,))) as client:
        allowed = await preflight(client, ORIGIN)
        assert allowed["access-control-allow-origin"] == ORIGIN
        assert allowed["access-control-allow-credentials"] == "true"
        assert allowed["access-control-allow-methods"] == "GET, POST"

        for origin in ("https://evil.example", f"{ORIGIN}.evil.example", "null"):
            assert "access-control-allow-origin" not in await preflight(client, origin)


@pytest.mark.parametrize(
    "origin",
    ["*", "null", "https://app.example.com/", "app.example.com", "https://*.example.com", ""],
)
def test_malformed_origins_are_refused_at_startup(
    origin: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"):
        monkeypatch.setenv(name, "test")
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 32)
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", f'["{origin}"]')

    with pytest.raises(ValidationError, match="is not an origin"):
        Settings(_env_file=None)  # pyright: ignore[reportCallIssue]
