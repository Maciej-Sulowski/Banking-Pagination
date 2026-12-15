from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

type Environment = Literal["local", "test", "production"]

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    # An absolute path keeps the result independent of the current working directory.
    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "Banking Pagination API"
    environment: Environment = "local"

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
