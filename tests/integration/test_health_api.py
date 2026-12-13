from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.auth.dependencies import (
    get_current_user,
)
from app.db.session import get_db
from app.main import app


class FakeDatabaseSession:
    """
    Fake asynchronous database session.

    These health tests must never connect to PostgreSQL.
    """

    def __init__(
        self,
        should_fail: bool = False,
    ) -> None:

        self.should_fail = (
            should_fail
        )

        if should_fail:
            self.execute = AsyncMock(
                side_effect=RuntimeError(
                    "database unavailable"
                )
            )
        else:
            self.execute = AsyncMock()


def test_liveness_does_not_require_database():
    """
    Liveness must work even when the database
    dependency is unavailable.
    """

    async def database_must_not_be_called():
        raise AssertionError(
            "Liveness endpoint must not access database."
        )
        yield

    app.dependency_overrides[
        get_db
    ] = database_must_not_be_called

    try:
        with TestClient(app) as client:

            response = client.get(
                "/health/live"
            )

        assert (
            response.status_code
            == 200
        )

        assert response.json() == {
            "status": "ok",
        }

    finally:
        app.dependency_overrides.pop(
            get_db,
            None,
        )


def test_readiness_returns_200_when_database_is_available():
    """
    Readiness returns 200 when the database
    health check succeeds.
    """

    fake_db = FakeDatabaseSession()

    async def override_get_db():
        yield fake_db

    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(app) as client:

            response = client.get(
                "/health/ready"
            )

        assert (
            response.status_code
            == 200
        )

        assert response.json() == {
            "status": "ready",
        }

        fake_db.execute.assert_awaited_once()

    finally:
        app.dependency_overrides.pop(
            get_db,
            None,
        )


def test_readiness_returns_503_when_database_is_unavailable():
    """
    Readiness returns 503 when the database
    health check fails.
    """

    fake_db = FakeDatabaseSession(
        should_fail=True
    )

    async def override_get_db():
        yield fake_db

    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(
            app,
            raise_server_exceptions=False,
        ) as client:

            response = client.get(
                "/health/ready"
            )

        assert (
            response.status_code
            == 503
        )

        data = response.json()

        assert data["detail"] == {
            "status": "not_ready",
            "reason": (
                "database_unavailable"
            ),
        }

        fake_db.execute.assert_awaited_once()

    finally:
        app.dependency_overrides.pop(
            get_db,
            None,
        )


def test_readiness_does_not_require_authentication():
    """
    Readiness is an operational endpoint and must
    not require an authenticated user.
    """

    fake_db = FakeDatabaseSession()

    async def override_get_db():
        yield fake_db

    async def authentication_must_not_be_called():
        raise AssertionError(
            "Readiness must not require authentication."
        )

    app.dependency_overrides[
        get_db
    ] = override_get_db

    app.dependency_overrides[
        get_current_user
    ] = authentication_must_not_be_called

    try:
        with TestClient(app) as client:

            response = client.get(
                "/health/ready"
            )

        assert (
            response.status_code
            == 200
        )

        assert response.json() == {
            "status": "ready",
        }

        fake_db.execute.assert_awaited_once()

    finally:
        app.dependency_overrides.pop(
            get_db,
            None,
        )

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )


def test_health_endpoints_return_security_headers():
    """
    Health endpoints must retain the application's
    baseline security headers.
    """

    fake_db = FakeDatabaseSession()

    async def override_get_db():
        yield fake_db

    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:
        with TestClient(app) as client:

            live_response = client.get(
                "/health/live"
            )

            ready_response = client.get(
                "/health/ready"
            )

        assert (
            live_response.status_code
            == 200
        )

        assert (
            ready_response.status_code
            == 200
        )

        assert (
            live_response.headers.get(
                "X-Content-Type-Options"
            )
            == "nosniff"
        )

        assert (
            live_response.headers.get(
                "X-Frame-Options"
            )
            == "DENY"
        )

        assert (
            ready_response.headers.get(
                "X-Content-Type-Options"
            )
            == "nosniff"
        )

        assert (
            ready_response.headers.get(
                "X-Frame-Options"
            )
            == "DENY"
        )

    finally:
        app.dependency_overrides.pop(
            get_db,
            None,
        )