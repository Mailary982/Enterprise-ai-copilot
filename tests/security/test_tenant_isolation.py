import uuid
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.auth.jwt import create_access_token
from app.auth.schemas import AuthenticatedUser
from app.db.session import get_db
from app.main import app


client = TestClient(app)


USER_ID = uuid.UUID(
    "11111111-1111-1111-1111-111111111111"
)

TENANT_A = uuid.UUID(
    "00000000-0000-0000-0000-000000000001"
)

TENANT_B = uuid.UUID(
    "00000000-0000-0000-0000-000000000002"
)


async def override_get_db():
    yield None


app.dependency_overrides[
    get_db
] = override_get_db


def test_user_can_only_query_authenticated_tenant() -> None:

    current_user = AuthenticatedUser(
        user_id=USER_ID,
        tenant_id=TENANT_A,
        email="user@example.com",
        is_admin=False,
    )

    async def override_current_user() -> AuthenticatedUser:
        return current_user

    app.dependency_overrides[
        get_current_user
    ] = override_current_user

    token = create_access_token(
        user_id=str(USER_ID),
        tenant_id=str(TENANT_A),
    )

    with patch(
        "app.api.routes.chat.RAGService"
    ) as mock_service_class:

        mock_service = (
            mock_service_class.return_value
        )

        mock_service.answer = AsyncMock(
            return_value=(
                "Tenant A answer.",
                [],
            )
        )

        response = client.post(
            "/chat",
            headers={
                "Authorization": f"Bearer {token}"
            },
            params={
                "question": "What is our policy?"
            },
        )

    assert response.status_code == 200

    mock_service.answer.assert_awaited_once_with(
        question="What is our policy?",
        tenant_id=TENANT_A,
    )


def test_tenant_b_cannot_be_selected_by_client() -> None:

    current_user = AuthenticatedUser(
        user_id=USER_ID,
        tenant_id=TENANT_A,
        email="user@example.com",
        is_admin=False,
    )

    async def override_current_user() -> AuthenticatedUser:
        return current_user

    app.dependency_overrides[
        get_current_user
    ] = override_current_user

    token = create_access_token(
        user_id=str(USER_ID),
        tenant_id=str(TENANT_A),
    )

    with patch(
        "app.api.routes.chat.RAGService"
    ) as mock_service_class:

        mock_service = (
            mock_service_class.return_value
        )

        mock_service.answer = AsyncMock(
            return_value=(
                "Tenant A answer.",
                [],
            )
        )

        response = client.post(
            "/chat",
            headers={
                "Authorization": f"Bearer {token}"
            },
            params={
                "question": "What is our policy?"
            },
            json={
                "tenant_id": str(TENANT_B),
            },
        )

    assert response.status_code == 200

    mock_service.answer.assert_awaited_once_with(
        question="What is our policy?",
        tenant_id=TENANT_A,
    )