import asyncio

import pytest

from app.core.rate_limit import RateLimit, RateLimiter, TooManyRequestsError, client_network


def limit(limits: str, *key: str) -> RateLimit:
    return RateLimit(limits, key or ("login", "1.2.3.4"))


async def fail(limiter: RateLimiter, *rate_limits: RateLimit) -> None:
    with pytest.raises(ValueError, match="wrong password"):
        async with limiter.limit_failures(*rate_limits, failure=ValueError):
            raise ValueError("wrong password")


async def succeed(limiter: RateLimiter, *rate_limits: RateLimit) -> None:
    async with limiter.limit_failures(*rate_limits, failure=ValueError):
        pass


class TestHit:
    async def test_rejects_attempt_over_the_limit_with_retry_after(self) -> None:
        limiter = RateLimiter()
        for _ in range(2):
            await limiter.hit(limit("2/minute"))

        with pytest.raises(TooManyRequestsError) as exc_info:
            await limiter.hit(limit("2/minute"))

        assert 1 <= exc_info.value.retry_after_seconds <= 60
        assert exc_info.value.response_headers() == {
            "Retry-After": str(exc_info.value.retry_after_seconds)
        }

    async def test_counts_each_key_separately(self) -> None:
        limiter = RateLimiter()
        await limiter.hit(limit("1/minute", "1.2.3.4"))

        await limiter.hit(limit("1/minute", "5.6.7.8"))


class TestLimitFailures:
    async def test_success_does_not_count(self) -> None:
        limiter = RateLimiter()

        for _ in range(5):
            await succeed(limiter, limit("1/minute"))

    async def test_rejects_once_failures_use_up_the_limit(self) -> None:
        limiter = RateLimiter()
        for _ in range(2):
            await fail(limiter, limit("2/minute"))

        with pytest.raises(TooManyRequestsError):
            await succeed(limiter, limit("2/minute"))

    async def test_applies_every_limit_of_a_combined_one(self) -> None:
        limiter = RateLimiter()
        for _ in range(2):
            await fail(limiter, limit("5/minute;2/hour"))

        with pytest.raises(TooManyRequestsError) as exc_info:
            await succeed(limiter, limit("5/minute;2/hour"))

        assert exc_info.value.retry_after_seconds > 60

    async def test_rejected_attempt_does_not_count_against_other_limits(self) -> None:
        limiter = RateLimiter()
        tight, loose = limit("1/minute", "tight"), limit("2/minute", "loose")
        await fail(limiter, tight, loose)
        for _ in range(5):
            with pytest.raises(TooManyRequestsError):
                await succeed(limiter, tight, loose)

        await succeed(limiter, loose)

    async def test_parallel_attempts_cannot_exceed_the_limit(self) -> None:
        limiter = RateLimiter()
        started = 0
        finish = asyncio.Event()

        async def attempt() -> None:
            nonlocal started
            async with limiter.limit_failures(limit("3/minute"), failure=ValueError):
                started += 1
                await finish.wait()
                raise ValueError("wrong password")

        attempts = [asyncio.create_task(attempt()) for _ in range(10)]
        # Every attempt over the limit ends at once; the others wait for `finish`.
        async with asyncio.timeout(5):
            for rejected in attempts[3:]:
                with pytest.raises(TooManyRequestsError):
                    await rejected
        assert started == 3

        finish.set()
        results = await asyncio.gather(*attempts[:3], return_exceptions=True)
        assert all(isinstance(result, ValueError) for result in results)

    async def test_interrupted_attempt_frees_its_place(self) -> None:
        limiter = RateLimiter()
        with pytest.raises(RuntimeError):
            async with limiter.limit_failures(limit("1/minute"), failure=ValueError):
                raise RuntimeError("database is down")

        await succeed(limiter, limit("1/minute"))


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("203.0.113.7", "203.0.113.7"),
        ("::ffff:203.0.113.7", "203.0.113.7"),
        ("2001:db8:1:2:aaaa::1", "2001:db8:1:2::/64"),
        ("2001:db8:1:2:bbbb::9", "2001:db8:1:2::/64"),
        ("fe80::1%eth0", "fe80::/64"),
        ("testclient", "testclient"),
    ],
)
def test_client_network(host: str, expected: str) -> None:
    assert client_network(host) == expected
