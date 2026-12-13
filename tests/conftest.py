import pytest

from app.api.rate_limit_dependencies import (
    AUTH_RATE_LIMITER,
    CHAT_RATE_LIMITER,
)


@pytest.fixture(autouse=True)
def reset_rate_limiters():
    """
    Ensure every test starts with clean rate-limit state.

    The application uses process-wide in-memory rate limiters,
    so their state must not leak from one test into another.
    """

    AUTH_RATE_LIMITER.reset()
    CHAT_RATE_LIMITER.reset()

    yield

    AUTH_RATE_LIMITER.reset()
    CHAT_RATE_LIMITER.reset()
