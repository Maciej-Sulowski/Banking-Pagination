from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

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

    @property
    def docs_enabled(self) -> bool:
        return self.environment != "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
