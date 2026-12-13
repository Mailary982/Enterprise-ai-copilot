import uuid

import jwt
import pytest

from app.auth.jwt import (
    JWTConfigurationError,
    create_access_token,
    decode_access_token,
)


def test_create_and_decode_access_token() -> None:

    user_id = str(
        uuid.uuid4()
    )

    tenant_id = str(
        uuid.uuid4()
    )

    token = create_access_token(
        user_id=user_id,
        tenant_id=tenant_id,
    )

    payload = decode_access_token(
        token
    )

    assert payload["sub"] == user_id

    assert (
        payload["tenant_id"]
        == tenant_id
    )

    assert (
        payload["type"]
        == "access"
    )


def test_invalid_token_is_rejected() -> None:

    with pytest.raises(
        JWTConfigurationError
    ):
        decode_access_token(
            "invalid.token.value"
        )


def test_tampered_token_is_rejected() -> None:

    user_id = str(
        uuid.uuid4()
    )

    tenant_id = str(
        uuid.uuid4()
    )

    token = create_access_token(
        user_id=user_id,
        tenant_id=tenant_id,
    )

    parts = token.split(".")

    tampered_token = (
        parts[0]
        + "."
        + parts[1]
        + ".tampered"
    )

    with pytest.raises(
        JWTConfigurationError
    ):
        decode_access_token(
            tampered_token
        )


def test_wrong_token_type_is_rejected() -> None:

    from app.auth.jwt import _get_secret_key
    from app.config.settings import (
        get_settings,
    )

    settings = get_settings()

    token = jwt.encode(
        {
            "sub": str(
                uuid.uuid4()
            ),
            "tenant_id": str(
                uuid.uuid4()
            ),
            "type": "refresh",
        },
        _get_secret_key(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(
        JWTConfigurationError
    ):
        decode_access_token(
            token
        )