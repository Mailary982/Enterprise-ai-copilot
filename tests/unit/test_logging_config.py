import json
import logging

from app.logging_config import (
    JSONFormatter,
)


def test_json_formatter_returns_valid_json() -> None:

    formatter = JSONFormatter()

    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="test message",
        args=(),
        exc_info=None,
    )

    output = formatter.format(
        record
    )

    data = json.loads(output)

    assert data["level"] == "INFO"

    assert (
        data["logger"]
        == "test.logger"
    )

    assert (
        data["message"]
        == "test message"
    )

    assert "timestamp" in data


def test_json_formatter_includes_structured_fields() -> None:

    formatter = JSONFormatter()

    record = logging.LogRecord(
        name="enterprise_ai_copilot.http",
        level=logging.INFO,
        pathname=__file__,
        lineno=20,
        msg=(
            "request_completed "
            "method=%s path=%s status=%d"
        ),
        args=(
            "GET",
            "/health",
            200,
        ),
        exc_info=None,
    )

    record.event = (
        "request_completed"
    )

    record.request_id = (
        "test-request-id"
    )

    record.http_method = "GET"

    record.http_path = "/health"

    record.http_status = 200

    record.duration_ms = 2.41

    output = formatter.format(
        record
    )

    data = json.loads(output)

    assert (
        data["event"]
        == "request_completed"
    )

    assert (
        data["request_id"]
        == "test-request-id"
    )

    assert (
        data["http_method"]
        == "GET"
    )

    assert (
        data["http_path"]
        == "/health"
    )

    assert (
        data["http_status"]
        == 200
    )

    assert (
        data["duration_ms"]
        == 2.41
    )


def test_json_formatter_preserves_message() -> None:

    formatter = JSONFormatter()

    record = logging.LogRecord(
        name="enterprise_ai_copilot.http",
        level=logging.INFO,
        pathname=__file__,
        lineno=30,
        msg=(
            "request_completed "
            "method=%s path=%s "
            "status=%d"
        ),
        args=(
            "GET",
            "/health",
            200,
        ),
        exc_info=None,
    )

    output = formatter.format(
        record
    )

    data = json.loads(output)

    assert (
        data["message"]
        == (
            "request_completed "
            "method=GET path=/health "
            "status=200"
        )
    )


def test_json_formatter_includes_exception() -> None:

    formatter = JSONFormatter()

    try:
        raise RuntimeError(
            "internal test failure"
        )

    except RuntimeError:

        record = logging.LogRecord(
            name="test.logger",
            level=logging.ERROR,
            pathname=__file__,
            lineno=50,
            msg="request failed",
            args=(),
            exc_info=__import__(
                "sys"
            ).exc_info(),
        )

    output = formatter.format(
        record
    )

    data = json.loads(output)

    assert (
        data["message"]
        == "request failed"
    )

    assert (
        "exception" in data
    )

    assert (
        "RuntimeError"
        in data["exception"]
    )

    assert (
        "internal test failure"
        in data["exception"]
    )


def test_json_formatter_does_not_create_sensitive_fields() -> None:

    formatter = JSONFormatter()

    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=70,
        msg="authentication event",
        args=(),
        exc_info=None,
    )

    record.event = (
        "authentication"
    )

    output = formatter.format(
        record
    )

    data = json.loads(output)

    assert "password" not in data

    assert "token" not in data

    assert "api_key" not in data

    assert "authorization" not in data