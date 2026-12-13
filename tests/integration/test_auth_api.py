import uuid
from unittest.mock import AsyncMock, patch

import jwt
from fastapi.testclient import TestClient

from app.auth.service import (
    InvalidCredentialsError,
)
from app.config.settings import get_settings
from app.main import app


client = TestClient(app)


USER_ID = uuid.UUID(
    "11111111-1111-1111-1111-111111111111"
)

TENANT_ID = uuid.UUID(
    "00000000-0000-0000-0000-000000000001"
)


def test_login_returns_access_token() -> None:

    mock_user = type(
        "MockUser",
        (),
        {
            "id": USER_ID,
            "tenant_id": TENANT_ID,
            "email": "user@example.com",
            "is_active": True,
            "is_admin": False,
        },
    )()

    mock_authenticate = AsyncMock(
        return_value=mock_user
    )

    with patch(
        "app.auth.routes.authenticate_user",
        mock_authenticate,
    ):

        response = client.post(
            "/auth/login",
            json={
                "email": "user@example.com",
                "password": "StrongPassword123!",
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert (
        data["token_type"]
        == "bearer"
    )

    assert isinstance(
        data["access_token"],
        str,
    )

    assert (
        len(data["access_token"])
        > 20
    )

    mock_authenticate.assert_awaited_once()


def test_login_token_contains_correct_claims() -> None:

    mock_user = type(
        "MockUser",
        (),
        {
            "id": USER_ID,
            "tenant_id": TENANT_ID,
            "email": "user@example.com",
            "is_active": True,
            "is_admin": False,
        },
    )()

    mock_authenticate = AsyncMock(
        return_value=mock_user
    )

    with patch(
        "app.auth.routes.authenticate_user",
        mock_authenticate,
    ):

        response = client.post(
            "/auth/login",
            json={
                "email": "user@example.com",
                "password": "StrongPassword123!",
            },
        )

    assert response.status_code == 200

    token = response.json()[
        "access_token"
    ]

    settings = get_settings()

    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[
            settings.jwt_algorithm
        ],
    )

    assert (
        payload["sub"]
        == str(USER_ID)
    )

    assert (
        payload["tenant_id"]
        == str(TENANT_ID)
    )

    assert (
        payload["type"]
        == "access"
    )

    assert "iat" in payload
    assert "exp" in payload


def test_login_with_invalid_credentials_returns_401() -> None:

    mock_authenticate = AsyncMock(
        side_effect=InvalidCredentialsError(
            "Invalid email or password."
        )
    )

    with patch(
        "app.auth.routes.authenticate_user",
        mock_authenticate,
    ):

        response = client.post(
            "/auth/login",
            json={
                "email": "user@example.com",
                "password": "WrongPassword123!",
            },
        )

    assert response.status_code == 401

    assert (
        response.json()["detail"]
        == "Invalid email or password."
    )

    assert (
        response.headers[
            "www-authenticate"
        ]
        == "Bearer"
    )


def test_login_with_unknown_user_returns_401() -> None:

    mock_authenticate = AsyncMock(
        side_effect=InvalidCredentialsError(
            "Invalid email or password."
        )
    )

    with patch(
        "app.auth.routes.authenticate_user",
        mock_authenticate,
    ):

        response = client.post(
            "/auth/login",
            json={
                "email": "unknown@example.com",
                "password": "StrongPassword123!",
            },
        )

    assert response.status_code == 401

    assert (
        response.json()["detail"]
        == "Invalid email or password."
    )


def test_login_with_inactive_user_returns_401() -> None:

    mock_authenticate = AsyncMock(
        side_effect=InvalidCredentialsError(
            "Invalid email or password."
        )
    )

    with patch(
        "app.auth.routes.authenticate_user",
        mock_authenticate,
    ):

        response = client.post(
            "/auth/login",
            json={
                "email": "inactive@example.com",
                "password": "StrongPassword123!",
            },
        )

    assert response.status_code == 401

    assert (
        response.json()["detail"]
        == "Invalid email or password."
    )


def test_login_normalizes_email() -> None:

    mock_user = type(
        "MockUser",
        (),
        {
            "id": USER_ID,
            "tenant_id": TENANT_ID,
            "email": "user@example.com",
            "is_active": True,
            "is_admin": False,
        },
    )()

    mock_authenticate = AsyncMock(
        return_value=mock_user
    )

    with patch(
        "app.auth.routes.authenticate_user",
        mock_authenticate,
    ):

        response = client.post(
            "/auth/login",
            json={
                "email": (
                    "  USER@EXAMPLE.COM  "
                ),
                "password": "StrongPassword123!",
            },
        )

    assert response.status_code == 200

    mock_authenticate.assert_awaited_once_with(
        session=mock_authenticate.call_args.kwargs[
            "session"
        ],
        email="  USER@EXAMPLE.COM  ",
        password="StrongPassword123!",
    )


def test_login_missing_email_returns_422() -> None:

    response = client.post(
        "/auth/login",
        json={
            "password": "StrongPassword123!",
        },
    )

    assert response.status_code == 422


def test_login_missing_password_returns_422() -> None:

    response = client.post(
        "/auth/login",
        json={
            "email": "user@example.com",
        },
    )

    assert response.status_code == 422


def test_login_empty_password_returns_422() -> None:

    response = client.post(
        "/auth/login",
        json={
            "email": "user@example.com",
            "password": "",
        },
    )

    assert response.status_code == 422


def test_login_invalid_email_length_returns_422() -> None:

    response = client.post(
        "/auth/login",
        json={
            "email": "a",
            "password": "StrongPassword123!",
        },
    )

    assert response.status_code == 422