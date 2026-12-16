import pytest
from limits import parse

from app.core.rate_limit import RateLimiter, TooManyRequestsError

KEY = ("login", "1.2.3.4")


async def test_allows_attempts_up_to_the_limit() -> None:
    limiter = RateLimiter()

    for _ in range(3):
        await limiter.hit(parse("3/minute"), *KEY)


async def test_rejects_attempt_over_the_limit_with_retry_after() -> None:
    limiter = RateLimiter()
    limit = parse("2/minute")
    await limiter.hit(limit, *KEY)
    await limiter.hit(limit, *KEY)

    with pytest.raises(TooManyRequestsError) as exc_info:
        await limiter.hit(limit, *KEY)

    assert 1 <= exc_info.value.retry_after_seconds <= 60
    assert exc_info.value.response_headers() == {
        "Retry-After": str(exc_info.value.retry_after_seconds)
    }


async def test_counts_each_key_separately() -> None:
    limiter = RateLimiter()
    limit = parse("1/minute")
    await limiter.hit(limit, *KEY)

    await limiter.hit(limit, "login", "5.6.7.8")


async def test_check_does_not_count_an_attempt() -> None:
    limiter = RateLimiter()
    limit = parse("1/minute")

    for _ in range(3):
        await limiter.check(limit, *KEY)


async def test_check_rejects_once_recorded_attempts_use_up_the_limit() -> None:
    limiter = RateLimiter()
    limit = parse("2/minute")
    for _ in range(3):
        await limiter.record(limit, *KEY)  # never raises, even over the limit

    with pytest.raises(TooManyRequestsError):
        await limiter.check(limit, *KEY)
