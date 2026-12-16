import math
import time
from http import HTTPStatus
from typing import Annotated, NoReturn

from fastapi import Depends, Request
from limits import RateLimitItem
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


class RateLimiter:
    """Counts attempts per key in a moving time window.

    Counters live in process memory: each application instance limits on its own.
    Several instances would need shared storage such as Redis (see ADR 0006).
    """

    def __init__(self) -> None:
        # A moving window has no boundary at which an attacker gets a fresh allowance.
        self._strategy = MovingWindowRateLimiter(MemoryStorage())

    async def hit(self, limit: RateLimitItem, *identifiers: str) -> None:
        """Count an attempt, and reject it when the limit is already used up."""
        if not await self._strategy.hit(limit, *identifiers):
            await self._reject(limit, *identifiers)

    async def check(self, limit: RateLimitItem, *identifiers: str) -> None:
        """Reject when the limit is used up, without counting an attempt."""
        if not await self._strategy.test(limit, *identifiers):
            await self._reject(limit, *identifiers)

    async def record(self, limit: RateLimitItem, *identifiers: str) -> None:
        """Count an attempt that was already handled, such as a failed login."""
        await self._strategy.hit(limit, *identifiers)

    async def _reject(self, limit: RateLimitItem, *identifiers: str) -> NoReturn:
        stats = await self._strategy.get_window_stats(limit, *identifiers)
        raise TooManyRequestsError(max(1, math.ceil(stats.reset_time - time.time())))


def get_rate_limiter(request: Request) -> RateLimiter:
    rate_limiter: RateLimiter = request.app.state.rate_limiter
    return rate_limiter


type RateLimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]
