from fastapi import HTTPException, Request, status

from app.api.rate_limit import (
    InMemoryRateLimiter,
)


AUTH_RATE_LIMITER = InMemoryRateLimiter(
    max_requests=5,
    window_seconds=60,
)


CHAT_RATE_LIMITER = InMemoryRateLimiter(
    max_requests=30,
    window_seconds=60,
)


def _get_client_key(
    request: Request,
) -> str:

    client = request.client

    if client is None:
        return "unknown"

    return client.host


def check_auth_rate_limit(
    request: Request,
) -> None:

    key = (
        f"auth:{_get_client_key(request)}"
    )

    allowed, retry_after = (
        AUTH_RATE_LIMITER.check(key)
    )

    if not allowed:

        raise HTTPException(
            status_code=(
                status.HTTP_429_TOO_MANY_REQUESTS
            ),
            detail=(
                "Too many authentication "
                "requests. Please retry later."
            ),
            headers={
                "Retry-After": str(
                    retry_after
                )
            },
        )


def check_chat_rate_limit(
    request: Request,
) -> None:

    key = (
        f"chat:{_get_client_key(request)}"
    )

    allowed, retry_after = (
        CHAT_RATE_LIMITER.check(key)
    )

    if not allowed:

        raise HTTPException(
            status_code=(
                status.HTTP_429_TOO_MANY_REQUESTS
            ),
            detail=(
                "Too many chat requests. "
                "Please retry later."
            ),
            headers={
                "Retry-After": str(
                    retry_after
                )
            },
        )