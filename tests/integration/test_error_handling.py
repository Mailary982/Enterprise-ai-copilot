from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.api.errors import AppError
from app.auth.dependencies import get_current_user
from app.auth.schemas import AuthenticatedUser
from app.main import app


client = TestClient(
    app,
    raise_server_exceptions=False,
)


USER_ID = "11111111-1111-1111-1111-111111111111"
TENANT_ID = "00000000-0000-0000-0000-000000000001"


async def override_get_current_user() -> AuthenticatedUser:
    return AuthenticatedUser(
        user_id=USER_ID,
        tenant_id=TENANT_ID,
        email="test@example.com",
        is_admin=False,
    )


def test_application_error_returns_structured_response() -> None:

    app.dependency_overrides[
        get_current_user
    ] = override_get_current_user

    try:
        with patch(
            "app.api.routes.chat.RAGService"
        ) as mock_service_class:

            mock_service = (
                mock_service_class.return_value
            )

            mock_service.answer = AsyncMock(
                side_effect=AppError(
                    message="Test application error.",
                    status_code=400,
                    code="test_error",
                )
            )

            response = client.post(
                "/chat",
                params={
                    "question": "Test question"
                },
            )

        assert response.status_code == 400

        data = response.json()

        assert data == {
            "error": {
                "code": "test_error",
                "message": "Test application error.",
            }
        }

    finally:
        app.dependency_overrides.pop(
            get_current_user,
            None,
        )


def test_unexpected_error_returns_generic_500() -> None:

    app.dependency_overrides[
        get_current_user
    ] = override_get_current_user

    try:
        with patch(
            "app.api.routes.chat.RAGService"
        ) as mock_service_class:

            mock_service = (
                mock_service_class.return_value
            )

            mock_service.answer = AsyncMock(
                side_effect=RuntimeError(
                    "secret internal failure"
                )
            )

            response = client.post(
                "/chat",
                params={
                    "question": "Test question"
                },
            )

        assert response.status_code == 500

        data = response.json()

        assert data == {
            "error": {
                "code": "internal_server_error",
                "message": (
                    "An unexpected error occurred."
                ),
            }
        }

        assert (
            "secret internal failure"
            not in response.text
        )

    finally:
        app.dependency_overrides.pop(
            get_current_user,
            None,
        )


def test_validation_error_is_not_internal_server_error() -> None:

    response = client.post(
        "/auth/login",
        json={},
    )

    assert response.status_code == 422

    data = response.json()

    assert "detail" in data

    assert response.status_code != 500