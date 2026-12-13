from app.api.rate_limit import (
    InMemoryRateLimiter,
)


def test_rate_limiter_allows_requests_within_limit() -> None:

    limiter = InMemoryRateLimiter(
        max_requests=3,
        window_seconds=60,
    )

    assert limiter.check("client")[0] is True
    assert limiter.check("client")[0] is True
    assert limiter.check("client")[0] is True


def test_rate_limiter_rejects_after_limit() -> None:

    limiter = InMemoryRateLimiter(
        max_requests=2,
        window_seconds=60,
    )

    assert limiter.check("client")[0] is True
    assert limiter.check("client")[0] is True

    allowed, retry_after = (
        limiter.check("client")
    )

    assert allowed is False
    assert retry_after >= 1


def test_rate_limiter_isolated_by_key() -> None:

    limiter = InMemoryRateLimiter(
        max_requests=1,
        window_seconds=60,
    )

    assert (
        limiter.check("client-a")[0]
        is True
    )

    assert (
        limiter.check("client-a")[0]
        is False
    )

    assert (
        limiter.check("client-b")[0]
        is True
    )


def test_rate_limiter_reset() -> None:

    limiter = InMemoryRateLimiter(
        max_requests=1,
        window_seconds=60,
    )

    assert (
        limiter.check("client")[0]
        is True
    )

    assert (
        limiter.check("client")[0]
        is False
    )

    limiter.reset()

    assert (
        limiter.check("client")[0]
        is True
    )