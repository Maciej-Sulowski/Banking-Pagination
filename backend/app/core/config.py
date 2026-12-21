import re
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self

from fastapi import Depends, Request
from limits import parse_many
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

type Environment = Literal["local", "test", "production"]

API_V1_PREFIX = "/api/v1"

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]

# The key published in .env.example. Anyone can read it, so it must never sign real tokens.
EXAMPLE_JWT_SECRET_KEY = "local-development-only-replace-with-a-random-value"  # noqa: S105


class Settings(BaseSettings):
    # An absolute path keeps the result independent of the current working directory.
    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "Banking Pagination API"
    # Defaults to the strictest value: a deployment that forgets to set it must not
    # expose the API docs or accept the example JWT key.
    environment: Environment = "production"

    # No defaults for credentials: a misconfigured deployment must fail at startup.
    postgres_host: str = "localhost"
    postgres_port: int = 5434
    postgres_user: str
    postgres_password: SecretStr
    postgres_db: str

    # HS256 needs a key at least as long as its 256-bit output (RFC 7518, section 3.2).
    jwt_secret_key: SecretStr = Field(min_length=32)
    access_token_ttl: timedelta = timedelta(minutes=10)
    refresh_token_ttl: timedelta = timedelta(hours=12)
    # Browsers treat http://localhost as secure, so this can stay on during development.
    refresh_cookie_secure: bool = True

    # Empty, because the frontend and the API share one origin. Set it only to serve them from
    # different subdomains, e.g. CORS_ALLOWED_ORIGINS='["https://app.example.com"]'.
    cors_allowed_origins: list[str] = []

    # Limits use the "limits" notation, e.g. "10/minute" or "5/minute;10/hour".
    # Keep the hourly limit per email and IP far below the one per email: their ratio is
    # the number of networks an attacker needs to lock an account's owner out (ADR 0006).
    login_rate_limit_per_ip: str = "10/minute"
    login_rate_limit_per_email_and_ip: str = "5/minute;10/hour"
    login_rate_limit_per_email: str = "100/hour"

    @field_validator(
        "login_rate_limit_per_ip", "login_rate_limit_per_email_and_ip", "login_rate_limit_per_email"
    )
    @classmethod
    def validate_rate_limit(cls, value: str) -> str:
        parse_many(value)  # raises ValueError for an invalid limit, so startup fails early
        return value

    @field_validator("cors_allowed_origins")
    @classmethod
    def validate_origins(cls, value: list[str]) -> list[str]:
        for origin in value:
            # Browsers send exactly this form, so anything else would never match. It also
            # rules out "*" and "null", which would open the API to any site.
            if not re.fullmatch(r"https?://[a-z0-9.-]+(:\d+)?", origin):
                raise ValueError(f"{origin!r} is not an origin such as https://app.example.com")
        return value

    @model_validator(mode="after")
    def reject_example_key_in_production(self) -> Self:
        if (
            self.environment == "production"
            and self.jwt_secret_key.get_secret_value() == EXAMPLE_JWT_SECRET_KEY
        ):
            raise ValueError("JWT_SECRET_KEY still has the example value from .env.example")
        return self

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def docs_enabled(self) -> bool:
        return self.environment != "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]  # fields are loaded from env/.env


def get_request_settings(request: Request) -> Settings:
    """Return the settings the running application was created with."""
    settings: Settings = request.app.state.settings
    return settings


type SettingsDep = Annotated[Settings, Depends(get_request_settings)]
