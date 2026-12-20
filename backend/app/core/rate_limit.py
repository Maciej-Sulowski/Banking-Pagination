import math
import time
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from http import HTTPStatus
from ipaddress import IPv4Address, IPv6Network, ip_address
from typing import Annotated, NamedTuple, NoReturn

from fastapi import Depends, Request
from limits import RateLimitItem, parse_many
from limits.aio.storage import MemoryStorage
from limits.aio.strategies import MovingWindowRateLimiter

from app.core.errors import AppError


class TooManyRequestsError(AppError):
    status = HTTPStatus.TOO_MANY_REQUESTS
    type = "urn:problem:too-many-requests"
    title = "Too many requests"

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("Try again later.")
        self.retry_after_seconds = retry_after_seconds

    def response_headers(self) -> dict[str, str]:
        return {"Retry-After": str(self.retry_after_seconds)}


class RateLimit(NamedTuple):
    """Limits such as "5/minute;10/hour", counted separately for each key."""

    limits: str
    key: tuple[str, ...]


class RateLimiter:
    """Counts attempts per key in a moving time window.

    Counters live in process memory: each application instance limits on its own.
    Several instances would need shared storage such as Redis (see ADR 0006).
    """

    def __init__(self) -> None:
        # A moving window has no boundary at which an attacker gets a fresh allowance.
        self._strategy = MovingWindowRateLimiter(MemoryStorage())
        self._in_progress: Counter[str] = Counter()

    async def hit(self, rate_limit: RateLimit) -> None:
        """Count an attempt, and reject it when a limit is already used up."""
        for item in parse_many(rate_limit.limits):
            if not await self._strategy.hit(item, *rate_limit.key):
                await self._reject(item, rate_limit.key)

    @asynccontextmanager
    async def limit_failures(
        self, *rate_limits: RateLimit, failure: type[Exception]
    ) -> AsyncIterator[None]:
        """Run an attempt that counts only when it raises `failure`.

        Attempts in progress take up the allowance until their outcome is known.
        Otherwise a burst of parallel attempts would all pass before the first one fails.
        """
        # Each attempt remembers its place in the queue, so that one rejected for
        # coming late does not push out those that came before it.
        reserved: list[tuple[RateLimitItem, tuple[str, ...], int]] = []
        for rate_limit in rate_limits:
            for item in parse_many(rate_limit.limits):
                name = item.key_for(*rate_limit.key)
                self._in_progress[name] += 1
                reserved.append((item, rate_limit.key, self._in_progress[name]))
        try:
            for item, key, place in reserved:
                if not await self._strategy.test(item, *key, cost=place):
                    await self._reject(item, key)
            try:
                yield
            except failure:
                for item, key, _ in reserved:
                    await self._strategy.hit(item, *key)
                raise
        finally:
            for item, key, _ in reserved:
                name = item.key_for(*key)
                self._in_progress[name] -= 1
                if not self._in_progress[name]:
                    del self._in_progress[name]

    async def _reject(self, item: RateLimitItem, key: tuple[str, ...]) -> NoReturn:
        stats = await self._strategy.get_window_stats(item, *key)
        raise TooManyRequestsError(max(1, math.ceil(stats.reset_time - time.time())))


def client_network(host: str) -> str:
    """Return the part of a client address that identifies one client.

    An IPv6 client usually controls a whole /64 network, so counting single addresses
    would give it an unlimited supply of fresh allowances.
    """
    try:
        address = ip_address(host)
    except ValueError:
        return host
    if isinstance(address, IPv4Address):
        return str(address)
    if address.ipv4_mapped is not None:
        return str(address.ipv4_mapped)
    return str(IPv6Network((int(address), 64), strict=False))


def get_rate_limiter(request: Request) -> RateLimiter:
    rate_limiter: RateLimiter = request.app.state.rate_limiter
    return rate_limiter


type RateLimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]
