import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import EXAMPLE_JWT_SECRET_KEY, Environment, Settings
from tests.conftest import TEST_JWT_SECRET_KEY, make_settings


def test_missing_database_credentials_fail_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "JWT_SECRET_KEY"):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)  # pyright: ignore[reportCallIssue]  # fields are meant to come from env

    missing = {error["loc"][0] for error in exc_info.value.errors()}
    assert missing == {"postgres_user", "postgres_password", "postgres_db", "jwt_secret_key"}


def test_database_password_is_masked_in_repr() -> None:
    settings = make_settings()

    assert settings.postgres_password.get_secret_value() == "test"
    assert "SecretStr('**********')" in repr(settings)


def test_short_jwt_secret_key_is_rejected() -> None:
    with pytest.raises(ValidationError, match="jwt_secret_key"):
        Settings(
            _env_file=None,  # pyright: ignore[reportCallIssue]
            postgres_user="test",
            postgres_password=SecretStr("test"),
            postgres_db="test",
            jwt_secret_key=SecretStr("too-short"),
        )


def settings_with_example_key(environment: Environment) -> Settings:
    return Settings(
        _env_file=None,  # pyright: ignore[reportCallIssue]
        environment=environment,
        postgres_user="test",
        postgres_password=SecretStr("test"),
        postgres_db="test",
        jwt_secret_key=SecretStr(EXAMPLE_JWT_SECRET_KEY),
    )


def test_example_jwt_secret_key_is_rejected_in_production() -> None:
    with pytest.raises(ValidationError, match="example value"):
        settings_with_example_key("production")


def test_example_jwt_secret_key_is_allowed_for_local_development() -> None:
    assert settings_with_example_key("local").environment == "local"


def test_environment_defaults_to_production(monkeypatch: pytest.MonkeyPatch) -> None:
    # Forgetting to set ENVIRONMENT must not relax any check.
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    settings = Settings(
        _env_file=None,  # pyright: ignore[reportCallIssue]
        postgres_user="test",
        postgres_password=SecretStr("test"),
        postgres_db="test",
        jwt_secret_key=SecretStr(TEST_JWT_SECRET_KEY),
    )

    assert settings.environment == "production"
    assert settings.docs_enabled is False
