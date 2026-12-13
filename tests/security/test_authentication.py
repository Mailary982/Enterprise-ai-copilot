import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import jwt
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.auth.jwt import (
    _get_secret_key,
    create_access_token,
)
from app.auth.schemas import AuthenticatedUser
from app.config.settings import get_settings
from app.db.session import get_db
from app.main import app


client = TestClient(app)


USER_ID = uuid.UUID(
    "11111111-1111-1111-1111-111111111111"
)

TENANT_ID = uuid.UUID(
    "00000000-0000-0000-0000-000000000001"
)


CURRENT_USER = AuthenticatedUser(
    user_id=USER_ID,
    tenant_id=TENANT_ID,
    email="test@example.com",
    is_admin=False,
)


async def override_get_db():
    yield None


app.dependency_overrides[
    get_db
] = override_get_db


def make_token(
    user_id: uuid.UUID = USER_ID,
    tenant_id: uuid.UUID = TENANT_ID,
) -> str:

    return create_access_token(
        user_id=str(user_id),
        tenant_id=str(tenant_id),
    )


def test_chat_without_token_returns_401() -> None:

    app.dependency_overrides.pop(
        get_current_user,
        None,
    )

    response = client.post(
        "/chat",
        params={
            "question": (
                "What is the P1 response target?"
            )
        },
    )

    assert response.status_code == 401


def test_chat_with_invalid_token_returns_401() -> None:

    app.dependency_overrides.pop(
        get_current_user,
        None,
    )

    response = client.post(
        "/chat",
        headers={
            "Authorization": "Bearer invalid-token"
        },
        params={
            "question": (
                "What is the P1 response target?"
            )
        },
    )

    assert response.status_code == 401


def test_chat_with_tampered_token_returns_401() -> None:

    app.dependency_overrides.pop(
        get_current_user,
        None,
    )

    token = make_token()

    parts = token.split(".")

    tampered_token = (
        parts[0]
        + "."
        + parts[1]
        + ".tampered"
    )

    response = client.post(
        "/chat",
        headers={
            "Authorization": (
                f"Bearer {tampered_token}"
            )
        },
        params={
            "question": (
                "What is the P1 response target?"
            )
        },
    )

    assert response.status_code == 401


def test_expired_token_returns_401() -> None:

    app.dependency_overrides.pop(
        get_current_user,
        None,
    )

    settings = get_settings()

    now = datetime.now(
        timezone.utc
    )

    token = jwt.encode(
        {
            "sub": str(USER_ID),
            "tenant_id": str(TENANT_ID),
            "iat": now - timedelta(
                minutes=10
            ),
            "exp": now - timedelta(
                minutes=5
            ),
            "type": "access",
        },
        _get_secret_key(),
        algorithm=settings.jwt_algorithm,
    )

    response = client.post(
        "/chat",
        headers={
            "Authorization": f"Bearer {token}"
        },
        params={
            "question": (
                "What is the P1 response target?"
            )
        },
    )

    assert response.status_code == 401


def test_valid_token_allows_chat() -> None:

    async def override_current_user() -> AuthenticatedUser:
        return CURRENT_USER

    app.dependency_overrides[
        get_current_user
    ] = override_current_user

    token = make_token()

    with patch(
        "app.api.routes.chat.RAGService"
    ) as mock_service_class:

        mock_service = (
            mock_service_class.return_value
        )

        mock_service.answer = AsyncMock(
            return_value=(
                "The P1 response target is "
                "30 minutes [Evidence 1].",
                [],
            )
        )

        response = client.post(
            "/chat",
            headers={
                "Authorization": f"Bearer {token}"
            },
            params={
                "question": (
                    "What is the P1 response target?"
                )
            },
        )

    assert response.status_code == 200

    mock_service.answer.assert_awaited_once_with(
        question=(
            "What is the P1 response target?"
        ),
        tenant_id=TENANT_ID,
    )


def test_client_cannot_override_authenticated_tenant() -> None:

    async def override_current_user() -> AuthenticatedUser:
        return CURRENT_USER

    app.dependency_overrides[
        get_current_user
    ] = override_current_user

    token = make_token()

    attacker_tenant_id = uuid.UUID(
        "00000000-0000-0000-0000-000000000099"
    )

    with patch(
        "app.api.routes.chat.RAGService"
    ) as mock_service_class:

        mock_service = (
            mock_service_class.return_value
        )

        mock_service.answer = AsyncMock(
            return_value=(
                "The P1 response target is "
                "30 minutes [Evidence 1].",
                [],
            )
        )

        response = client.post(
            "/chat",
            headers={
                "Authorization": f"Bearer {token}"
            },
            params={
                "question": (
                    "What is the P1 response target?"
                )
            },
            json={
                "tenant_id": str(
                    attacker_tenant_id
                ),
            },
        )

    assert response.status_code == 200

    mock_service.answer.assert_awaited_once_with(
        question=(
            "What is the P1 response target?"
        ),
        tenant_id=TENANT_ID,
    )