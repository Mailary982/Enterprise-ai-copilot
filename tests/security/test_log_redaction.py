from __future__ import annotations

import json
import logging

from app.logging_config import JSONFormatter
from app.observability.redaction import redact_mapping, redact_sensitive_text


def test_sensitive_text_redaction() -> None:
    sample = (
        "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig "
        "gemini_api_key=AIzaSyA1234567890123456789012345 "
        "user=alice@enterprise.com"
    )
    redacted = redact_sensitive_text(sample)
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted
    assert "AIzaSyA1234567890123456789012345" not in redacted
    assert "alice@enterprise.com" not in redacted
    assert "a***@enterprise.com" in redacted


def test_json_formatter_redacts_secret_fields() -> None:
    formatter = JSONFormatter()
    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="Attempted auth with password=SuperSecret123!",
        args=(),
        exc_info=None,
    )
    record.authorization = "Bearer secret.jwt.token"
    record.nested = {"api_key": "AIzaSy12345678901234567890123456"}

    parsed = json.loads(formatter.format(record))
    assert "SuperSecret123!" not in parsed["message"]
    assert parsed["authorization"] == "[REDACTED]"
    assert parsed["nested"]["api_key"] == "[REDACTED]"

    cleaned = redact_mapping({"token": "abc", "safe": "ok"})
    assert cleaned["token"] == "[REDACTED]"
    assert cleaned["safe"] == "ok"
