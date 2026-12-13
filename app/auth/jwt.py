from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from app.config.settings import get_settings


class JWTConfigurationError(Exception):
    """Raised when JWT configuration is invalid."""


def _get_secret_key() -> str:
    settings = get_settings()

    if not settings.jwt_secret_key:
        raise JWTConfigurationError(
            "JWT secret key is not configured."
        )

    return settings.jwt_secret_key


def create_access_token(
    user_id: str,
    tenant_id: str,
) -> str:

    settings = get_settings()

    now = datetime.now(
        timezone.utc
    )

    expires_at = (
        now
        + timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )
    )

    payload: dict[str, Any] = {
        "sub": user_id,
        "tenant_id": tenant_id,
        "iat": now,
        "exp": expires_at,
        "type": "access",
    }

    return jwt.encode(
        payload,
        _get_secret_key(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(
    token: str,
) -> dict[str, Any]:

    settings = get_settings()

    try:
        payload = jwt.decode(
            token,
            _get_secret_key(),
            algorithms=[
                settings.jwt_algorithm
            ],
        )
    except jwt.PyJWTError as exc:
        raise JWTConfigurationError(
            "Invalid or expired access token."
        ) from exc

    if payload.get("type") != "access":
        raise JWTConfigurationError(
            "Invalid access token."
        )

    if not payload.get("sub"):
        raise JWTConfigurationError(
            "Access token is missing user identity."
        )

    if not payload.get("tenant_id"):
        raise JWTConfigurationError(
            "Access token is missing tenant identity."
        )

    return payload