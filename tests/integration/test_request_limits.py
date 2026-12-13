from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.auth.schemas import AuthenticatedUser
from app.main import app


client = TestClient(
    app,
    raise_server_exceptions=False,
)


async def override_get_current_user() -> AuthenticatedUser:
    return AuthenticatedUser(
        user_id=(
            "11111111-1111-1111-1111-111111111111"
        ),
        tenant_id=(
            "00000000-0000-0000-0000-000000000001"
        ),
        email="test@example.com",
        is_admin=False,
    )


def test_chat_accepts_question_at_maximum_length() -> None:

    app.dependency_overrides[
        get_current_user
    ] = override_get_current_user

    try:
        question = "a" * 4000

        response = client.post(
            "/chat",
            params={
                "question": question
            },
        )

        assert response.status_code != 422

    finally:
        app.dependency_overrides.pop(
            get_current_user,
            None,
        )


def test_chat_rejects_question_over_maximum_length() -> None:

    app.dependency_overrides[
        get_current_user
    ] = override_get_current_user

    try:
        question = "a" * 4001

        response = client.post(
            "/chat",
            params={
                "question": question
            },
        )

        assert response.status_code == 422

    finally:
        app.dependency_overrides.pop(
            get_current_user,
            None,
        )


def test_chat_rejects_empty_question() -> None:

    app.dependency_overrides[
        get_current_user
    ] = override_get_current_user

    try:
        response = client.post(
            "/chat",
            params={
                "question": ""
            },
        )

        assert response.status_code == 422

    finally:
        app.dependency_overrides.pop(
            get_current_user,
            None,
        )


def test_request_id_is_present_on_oversized_request() -> None:

    oversized_body = "x" * (
        10 * 1024 * 1024 + 1
    )

    response = client.post(
        "/auth/login",
        content=oversized_body,
        headers={
            "Content-Type": "application/json",
            "Content-Length": str(
                len(
                    oversized_body.encode(
                        "utf-8"
                    )
                )
            ),
        },
    )

    assert response.status_code == 413

    assert (
        response.headers.get(
            "X-Request-ID"
        )
        is not None
    )


def test_invalid_content_length_is_rejected() -> None:

    response = client.post(
        "/auth/login",
        content=b"test",
        headers={
            "Content-Length": "not-a-number",
        },
    )

    assert response.status_code == 400

    data = response.json()

    assert data == {
        "error": {
            "code": "invalid_content_length",
            "message": (
                "Invalid Content-Length "
                "header."
            ),
        }
    }