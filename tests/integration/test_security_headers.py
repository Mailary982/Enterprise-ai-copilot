from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


TEST_ENDPOINT = "/docs"


def test_security_headers_are_present() -> None:

    response = client.get(
        TEST_ENDPOINT
    )

    assert response.status_code == 200

    assert (
        response.headers[
            "X-Content-Type-Options"
        ]
        == "nosniff"
    )

    assert (
        response.headers[
            "X-Frame-Options"
        ]
        == "DENY"
    )

    assert (
        response.headers[
            "Referrer-Policy"
        ]
        == "strict-origin-when-cross-origin"
    )

    assert (
        response.headers[
            "Permissions-Policy"
        ]
        == (
            "camera=(), microphone=(), "
            "geolocation=()"
        )
    )


def test_response_contains_request_id() -> None:

    response = client.get(
        TEST_ENDPOINT
    )

    assert response.status_code == 200

    request_id = response.headers.get(
        "X-Request-ID"
    )

    assert request_id is not None

    assert len(request_id) > 0


def test_supplied_request_id_is_preserved() -> None:

    request_id = (
        "test-request-id-12345"
    )

    response = client.get(
        TEST_ENDPOINT,
        headers={
            "X-Request-ID": request_id
        },
    )

    assert response.status_code == 200

    assert (
        response.headers[
            "X-Request-ID"
        ]
        == request_id
    )


def test_different_requests_get_different_ids() -> None:

    first_response = client.get(
        TEST_ENDPOINT
    )

    second_response = client.get(
        TEST_ENDPOINT
    )

    first_id = first_response.headers[
        "X-Request-ID"
    ]

    second_id = second_response.headers[
        "X-Request-ID"
    ]

    assert first_id != second_id