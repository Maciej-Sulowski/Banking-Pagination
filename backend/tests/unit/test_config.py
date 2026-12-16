import pytest
from pydantic import ValidationError

from app.core.config import Settings
from tests.conftest import make_settings


def test_missing_database_credentials_fail_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)  # pyright: ignore[reportCallIssue]  # fields are meant to come from env

    missing = {error["loc"][0] for error in exc_info.value.errors()}
    assert missing == {"postgres_user", "postgres_password", "postgres_db"}


def test_database_password_is_masked_in_repr() -> None:
    settings = make_settings()

    assert settings.postgres_password.get_secret_value() == "test"
    assert "SecretStr('**********')" in repr(settings)
