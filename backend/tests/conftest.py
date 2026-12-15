from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from app.core.config import Environment, Settings
from app.main import create_app

TEST_JWT_SECRET_KEY = "test-secret-key-that-is-at-least-32-characters-long"


def make_settings(environment: Environment = "test") -> Settings:
    return Settings(
        # A developer's .env must not influence test results.
        _env_file=None,  # pyright: ignore[reportCallIssue]
        environment=environment,
        postgres_user="test",
        postgres_password=SecretStr("test"),
        postgres_db="test",
        jwt_secret_key=SecretStr(TEST_JWT_SECRET_KEY),
    )


@pytest.fixture
def settings() -> Settings:
    return make_settings()


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    # ASGITransport calls the app in-process, so no real server or network is involved.
    # HTTPS, because the client only sends cookies marked Secure over a secure connection.
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
        yield client
