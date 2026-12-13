import logging

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_request_logging_contains_request_id(
    caplog,
) -> None:

    with caplog.at_level(
        logging.INFO,
        logger=(
            "enterprise_ai_copilot.http"
        ),
    ):

        response = client.get(
            "/docs"
        )

    assert response.status_code == 200

    request_id = response.headers.get(
        "X-Request-ID"
    )

    assert request_id is not None

    messages = [
        record.getMessage()
        for record in caplog.records
        if (
            record.name
            == "enterprise_ai_copilot.http"
        )
    ]

    assert any(
        "request_completed" in message
        for message in messages
    )

    assert any(
        request_id in message
        for message in messages
    )


def test_request_logging_contains_status(
    caplog,
) -> None:

    with caplog.at_level(
        logging.INFO,
        logger=(
            "enterprise_ai_copilot.http"
        ),
    ):

        response = client.get(
            "/docs"
        )

    assert response.status_code == 200

    messages = [
        record.getMessage()
        for record in caplog.records
        if (
            record.name
            == "enterprise_ai_copilot.http"
        )
    ]

    assert any(
        "status=200" in message
        for message in messages
    )


def test_request_logging_contains_duration(
    caplog,
) -> None:

    with caplog.at_level(
        logging.INFO,
        logger=(
            "enterprise_ai_copilot.http"
        ),
    ):

        response = client.get(
            "/docs"
        )

    assert response.status_code == 200

    messages = [
        record.getMessage()
        for record in caplog.records
        if (
            record.name
            == "enterprise_ai_copilot.http"
        )
    ]

    assert any(
        "duration_ms=" in message
        for message in messages
    )


def test_oversized_request_is_logged(
    caplog,
) -> None:

    oversized_body = (
        "x"
        * (
            10 * 1024 * 1024
            + 1
        )
    )

    with caplog.at_level(
        logging.WARNING,
        logger=(
            "enterprise_ai_copilot.http"
        ),
    ):

        response = client.post(
            "/auth/login",
            content=oversized_body,
            headers={
                "Content-Type": (
                    "application/json"
                ),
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

    messages = [
        record.getMessage()
        for record in caplog.records
        if (
            record.name
            == "enterprise_ai_copilot.http"
        )
    ]

    assert any(
        "request_rejected" in message
        for message in messages
    )

    assert any(
        "reason=request_too_large"
        in message
        for message in messages
    )