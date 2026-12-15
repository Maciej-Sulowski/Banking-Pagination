import pytest
from limits import parse

from app.core.rate_limit import RateLimiter, TooManyRequestsError


async def test_allows_attempts_up_to_the_limit() -> None:
    limiter = RateLimiter()

    for _ in range(3):
        await limiter.check(parse("3/minute"), "login", "1.2.3.4")


async def test_rejects_attempt_over_the_limit_with_retry_after() -> None:
    limiter = RateLimiter()
    limit = parse("2/minute")
    await limiter.check(limit, "login", "1.2.3.4")
    await limiter.check(limit, "login", "1.2.3.4")

    with pytest.raises(TooManyRequestsError) as exc_info:
        await limiter.check(limit, "login", "1.2.3.4")

    assert 1 <= exc_info.value.retry_after_seconds <= 60
    assert exc_info.value.response_headers() == {
        "Retry-After": str(exc_info.value.retry_after_seconds)
    }


async def test_counts_each_key_separately() -> None:
    limiter = RateLimiter()
    limit = parse("1/minute")
    await limiter.check(limit, "login", "1.2.3.4")

    await limiter.check(limit, "login", "5.6.7.8")
