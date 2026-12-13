import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.api.rate_limit_dependencies import (
    AUTH_RATE_LIMITER,
    CHAT_RATE_LIMITER,
)
from app.auth.dependencies import get_current_user
from app.auth.schemas import AuthenticatedUser
from app.db.session import get_db
from app.main import app


TEST_TENANT_ID = uuid.UUID(
    "00000000-0000-0000-0000-000000000001"
)

TEST_USER_ID = uuid.UUID(
    "00000000-0000-0000-0000-000000000002"
)


class FakeAsyncSession:
    """
    Fake database session.

    These tests must never connect to PostgreSQL.
    """

    async def __aenter__(self):
        return self

    async def __aexit__(
        self,
        exc_type,
        exc,
        tb,
    ):
        return False


async def override_get_db():
    """
    Override the application's database dependency.

    No real PostgreSQL connection is created.
    """

    yield FakeAsyncSession()


def authenticated_user() -> AuthenticatedUser:
    """
    Fake authenticated user used by protected endpoints.
    """

    return AuthenticatedUser(
        user_id=TEST_USER_ID,
        tenant_id=TEST_TENANT_ID,
        email="test@example.com",
        is_admin=False,
    )


def login_user():
    """
    Fake user returned by authenticate_user().

    The login route expects the authenticated user
    to expose `id` and `tenant_id`.
    """

    return SimpleNamespace(
        id=TEST_USER_ID,
        tenant_id=TEST_TENANT_ID,
    )


@pytest.fixture()
def client() -> TestClient:
    """
    Create TestClient only after all dependency
    overrides have been registered.
    """

    app.dependency_overrides[
        get_db
    ] = override_get_db

    app.dependency_overrides[
        get_current_user
    ] = authenticated_user

    AUTH_RATE_LIMITER.reset()
    CHAT_RATE_LIMITER.reset()

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        AUTH_RATE_LIMITER.reset()
        CHAT_RATE_LIMITER.reset()

        app.dependency_overrides.pop(
            get_db,
            None,
        )

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )


def test_auth_rate_limit_returns_429(
    client: TestClient,
) -> None:
    """
    Authentication requests are allowed until the
    configured limit is reached.

    The next request must return HTTP 429.

    Authentication is mocked, so PostgreSQL is never
    accessed.
    """

    AUTH_RATE_LIMITER.reset()

    fake_user = login_user()

    with patch(
        "app.auth.routes.authenticate_user",
        new_callable=AsyncMock,
    ) as mock_authenticate:

        mock_authenticate.return_value = fake_user

        # Requests within the configured limit
        # should reach the authentication service.
        for _ in range(
            AUTH_RATE_LIMITER.max_requests
        ):
            response = client.post(
                "/auth/login",
                json={
                    "email": "test@example.com",
                    "password": "test-password",
                },
            )

            assert (
                response.status_code
                != 429
            )

        # Authentication should have been called
        # for every request that passed the limiter.
        assert (
            mock_authenticate.await_count
            == AUTH_RATE_LIMITER.max_requests
        )

        # This request exceeds the configured limit.
        blocked_response = client.post(
            "/auth/login",
            json={
                "email": "test@example.com",
                "password": "test-password",
            },
        )

        assert (
            blocked_response.status_code
            == 429
        )

        assert (
            blocked_response.headers.get(
                "Retry-After"
            )
            is not None
        )

        # The rate limiter must prevent this request
        # from reaching authentication.
        assert (
            mock_authenticate.await_count
            == AUTH_RATE_LIMITER.max_requests
        )

    AUTH_RATE_LIMITER.reset()


def test_chat_rate_limit_returns_429(
    client: TestClient,
) -> None:
    """
    Chat requests are allowed until the configured
    limit is reached.

    The next request must return HTTP 429.

    RAGService is mocked, so no database or external
    AI service is accessed.
    """

    CHAT_RATE_LIMITER.reset()

    with patch(
        "app.api.routes.chat.RAGService"
    ) as mock_service_class:

        mock_service = (
            mock_service_class.return_value
        )

        mock_service.answer = AsyncMock(
            return_value=(
                "Test answer.",
                [],
            )
        )

        # /chat expects question as a query parameter.
        for _ in range(
            CHAT_RATE_LIMITER.max_requests
        ):
            response = client.post(
                "/chat",
                params={
                    "question": "Test question",
                },
            )

            assert (
                response.status_code
                != 429
            )

        assert (
            mock_service.answer.await_count
            == CHAT_RATE_LIMITER.max_requests
        )

        # Next request must be blocked.
        blocked_response = client.post(
            "/chat",
            params={
                "question": "Test question",
            },
        )

        assert (
            blocked_response.status_code
            == 429
        )

        assert (
            blocked_response.headers.get(
                "Retry-After"
            )
            is not None
        )

        # RAGService must not be called for the
        # request rejected by the rate limiter.
        assert (
            mock_service.answer.await_count
            == CHAT_RATE_LIMITER.max_requests
        )

    CHAT_RATE_LIMITER.reset()


def test_rate_limit_is_resettable(
    client: TestClient,
) -> None:
    """
    Resetting the chat limiter should allow a new
    request immediately.
    """

    CHAT_RATE_LIMITER.reset()

    with patch(
        "app.api.routes.chat.RAGService"
    ) as mock_service_class:

        mock_service = (
            mock_service_class.return_value
        )

        mock_service.answer = AsyncMock(
            return_value=(
                "Test answer.",
                [],
            )
        )

        # Consume the configured limit.
        for _ in range(
            CHAT_RATE_LIMITER.max_requests
        ):
            response = client.post(
                "/chat",
                params={
                    "question": "Test question",
                },
            )

            assert (
                response.status_code
                != 429
            )

        # The next request should be blocked.
        blocked_response = client.post(
            "/chat",
            params={
                "question": "Test question",
            },
        )

        assert (
            blocked_response.status_code
            == 429
        )

        assert (
            blocked_response.headers.get(
                "Retry-After"
            )
            is not None
        )

        calls_before_reset = (
            mock_service.answer.await_count
        )

        # Reset the limiter.
        CHAT_RATE_LIMITER.reset()

        # A request after reset should be allowed.
        allowed_response = client.post(
            "/chat",
            params={
                "question": "Test question",
            },
        )

        assert (
            allowed_response.status_code
            != 429
        )

        assert (
            mock_service.answer.await_count
            == calls_before_reset + 1
        )

    CHAT_RATE_LIMITER.reset()