import threading
import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from pwdlib.hashers.argon2 import Argon2Hasher
from pydantic import SecretStr

from app.core.config import Settings
from app.core.security import (
    JWT_ALGORITHM,
    JWT_AUDIENCE,
    JWT_ISSUER,
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    password_needs_rehash,
    run_hashing,
    verify_password,
)
from tests.conftest import TEST_JWT_SECRET_KEY

USER_ID = uuid.UUID("3f2504e0-4f89-41d3-9a0c-0305e82c3301")


class TestPasswords:
    def test_hash_uses_argon2id_with_a_random_salt(self) -> None:
        first, second = hash_password("correct horse"), hash_password("correct horse")

        assert first.startswith("$argon2id$")
        assert first != second

    def test_verify_accepts_correct_and_rejects_wrong_password(self) -> None:
        password_hash = hash_password("correct horse")

        assert verify_password("correct horse", password_hash) is True
        assert verify_password("wrong horse", password_hash) is False

    def test_verify_without_hash_always_fails(self) -> None:
        assert verify_password("anything", None) is False

    def test_hash_with_current_parameters_needs_no_rehash(self) -> None:
        assert password_needs_rehash(hash_password("correct horse")) is False

    def test_hash_with_outdated_parameters_needs_rehash(self) -> None:
        outdated = Argon2Hasher(time_cost=1, memory_cost=8192).hash("correct horse")

        assert password_needs_rehash(outdated) is True

    async def test_hashing_runs_outside_the_event_loop_thread(self) -> None:
        assert await run_hashing(threading.get_ident) != threading.get_ident()


class TestAccessToken:
    def test_round_trip_returns_claims(self, settings: Settings) -> None:
        now = datetime.now(UTC).replace(microsecond=0)
        token = create_access_token(USER_ID, "staff", settings, now=now)

        claims = decode_access_token(token, settings)

        assert claims.sub == USER_ID
        assert claims.role == "staff"
        assert claims.exp == now + settings.access_token_ttl

    def test_expired_token_is_rejected(self, settings: Settings) -> None:
        issued_long_ago = datetime.now(UTC) - settings.access_token_ttl - timedelta(seconds=1)
        token = create_access_token(USER_ID, "customer", settings, now=issued_long_ago)

        with pytest.raises(InvalidTokenError):
            decode_access_token(token, settings)

    def test_token_signed_with_another_key_is_rejected(self, settings: Settings) -> None:
        other = settings.model_copy(update={"jwt_secret_key": SecretStr("x" * 32)})
        token = create_access_token(USER_ID, "customer", other)

        with pytest.raises(InvalidTokenError):
            decode_access_token(token, settings)

    def test_unsigned_token_is_rejected(self, settings: Settings) -> None:
        token = jwt.encode(self._claims(), key=None, algorithm="none")

        with pytest.raises(InvalidTokenError):
            decode_access_token(token, settings)

    @pytest.mark.parametrize(
        "override",
        [
            {"aud": "another-application"},
            {"iss": "another-issuer"},
            {"type": "refresh"},
            {"sub": "not-a-uuid"},
        ],
        ids=["audience", "issuer", "type", "subject"],
    )
    def test_token_with_wrong_claim_is_rejected(
        self, settings: Settings, override: dict[str, str]
    ) -> None:
        token = jwt.encode(self._claims() | override, TEST_JWT_SECRET_KEY, JWT_ALGORITHM)

        with pytest.raises(InvalidTokenError):
            decode_access_token(token, settings)

    def test_token_without_required_claim_is_rejected(self, settings: Settings) -> None:
        claims = self._claims()
        del claims["role"]
        token = jwt.encode(claims, TEST_JWT_SECRET_KEY, JWT_ALGORITHM)

        with pytest.raises(InvalidTokenError):
            decode_access_token(token, settings)

    @staticmethod
    def _claims() -> dict[str, object]:
        now = datetime.now(UTC)
        return {
            "sub": str(USER_ID),
            "role": "customer",
            "type": "access",
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "iat": now,
            "exp": now + timedelta(minutes=5),
        }


class TestRefreshToken:
    def test_tokens_are_unique_and_long(self) -> None:
        tokens = {generate_refresh_token() for _ in range(100)}

        assert len(tokens) == 100
        assert all(len(token) >= 43 for token in tokens)  # 32 bytes in base64url

    def test_hash_is_deterministic_and_hides_the_token(self) -> None:
        token = generate_refresh_token()

        assert hash_refresh_token(token) == hash_refresh_token(token)
        assert token not in hash_refresh_token(token)
