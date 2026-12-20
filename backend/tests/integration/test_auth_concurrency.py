"""Races between requests of one user.

These tests use separate, really committed sessions, unlike the shared test session,
because row locks only matter between transactions.
"""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from unittest.mock import patch

import pytest
from sqlalchemy import delete, text, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.db import create_session_factory
from app.core.security import hash_password
from app.modules.auth.service import (
    AuthService,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    IssuedTokens,
)
from app.modules.users.models import User, UserRole
from tests.integration.conftest import DEFAULT_PASSWORD

EMAIL = "concurrent@example.com"

type Sessions = async_sessionmaker[AsyncSession]


@pytest.fixture
async def sessions(engine: AsyncEngine) -> AsyncIterator[Sessions]:
    factory = create_session_factory(engine)
    async with factory() as session:
        session.add(
            User(
                email=EMAIL,
                full_name="Jane Doe",
                password_hash=hash_password(DEFAULT_PASSWORD),
                role=UserRole.CUSTOMER,
            )
        )
        await session.commit()
    yield factory
    async with factory() as session:
        await session.execute(delete(User).where(User.email == EMAIL))
        await session.commit()


async def wait_until_blocked(sessions: Sessions) -> None:
    """Wait until some transaction is waiting for a lock held by another one."""
    waiting = text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'")
    async with asyncio.timeout(5), sessions() as monitor:
        while not await monitor.scalar(waiting):
            await monitor.rollback()
            await asyncio.sleep(0.01)


async def run_during_refresh(
    sessions: Sessions,
    settings: Settings,
    refresh_token: str,
    other: Callable[[AuthService], Awaitable[object]],
) -> tuple[IssuedTokens, object]:
    """Start `other` after a refresh has issued its token, but before it commits."""
    issued, may_commit = asyncio.Event(), asyncio.Event()
    async with sessions() as first, sessions() as second:
        commit = first.commit

        async def delayed_commit() -> None:
            issued.set()
            await may_commit.wait()
            await commit()

        with patch.object(first, "commit", delayed_commit):
            refreshing = asyncio.create_task(AuthService(first, settings).refresh(refresh_token))
            await issued.wait()

            async def run_other() -> object:
                return await other(AuthService(second, settings))

            competing = asyncio.create_task(run_other())
            await wait_until_blocked(sessions)
            may_commit.set()
            tokens = await refreshing
            (result,) = await asyncio.gather(competing, return_exceptions=True)
    return tokens, result


async def login(sessions: Sessions, settings: Settings) -> str:
    async with sessions() as session:
        return (await AuthService(session, settings).login(EMAIL, DEFAULT_PASSWORD)).refresh_token


async def refresh(sessions: Sessions, settings: Settings, token: str) -> str:
    async with sessions() as session:
        return (await AuthService(session, settings).refresh(token)).refresh_token


async def test_reuse_during_a_refresh_also_revokes_the_token_being_issued(
    sessions: Sessions, settings: Settings
) -> None:
    stolen = await login(sessions, settings)
    current = await refresh(sessions, settings, stolen)

    issued, result = await run_during_refresh(
        sessions, settings, current, lambda service: service.refresh(stolen)
    )

    assert isinstance(result, InvalidRefreshTokenError)
    with pytest.raises(InvalidRefreshTokenError):
        await refresh(sessions, settings, issued.refresh_token)


async def test_logout_during_a_refresh_also_revokes_the_token_being_issued(
    sessions: Sessions, settings: Settings
) -> None:
    rotated = await login(sessions, settings)
    current = await refresh(sessions, settings, rotated)

    issued, result = await run_during_refresh(
        sessions, settings, current, lambda service: service.logout(rotated)
    )

    assert result is None
    with pytest.raises(InvalidRefreshTokenError):
        await refresh(sessions, settings, issued.refresh_token)


async def test_concurrent_refreshes_cannot_both_rotate_one_token(
    sessions: Sessions, settings: Settings
) -> None:
    token = await login(sessions, settings)

    _, result = await run_during_refresh(
        sessions, settings, token, lambda service: service.refresh(token)
    )

    assert isinstance(result, InvalidRefreshTokenError)


async def test_account_deactivated_while_hashing_cannot_sign_in(
    sessions: Sessions, settings: Settings
) -> None:
    async def deactivate_then_verify(*args: object) -> bool:
        async with sessions() as session:
            await session.execute(update(User).where(User.email == EMAIL).values(is_active=False))
            await session.commit()
        return True

    with (
        patch("app.modules.auth.service.run_hashing", deactivate_then_verify),
        pytest.raises(InvalidCredentialsError),
    ):
        await login(sessions, settings)


async def test_many_parallel_logins_succeed(sessions: Sessions, settings: Settings) -> None:
    tokens = await asyncio.gather(*(login(sessions, settings) for _ in range(20)))

    assert len(set(tokens)) == 20
