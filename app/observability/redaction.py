from __future__ import annotations

import re
from typing import Any

_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "secret",
        "jwt_secret_key",
        "api_key",
        "gemini_api_key",
        "authorization",
        "access_token",
        "refresh_token",
        "token",
        "private_key",
    }
)

_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}\b")
_API_KEY_RE = re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{20,}|sk-[0-9A-Za-z]{16,})\b")
_EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
_KV_SECRET_RE = re.compile(
    r"(?i)\b(password|secret|api[_-]?key|token)\s*[:=]\s*([^\s,;\"']+)"
)


def redact_sensitive_text(text: str) -> str:
    """Redact credentials, tokens, API keys, and email local parts from log text."""
    if not text:
        return text

    redacted = _BEARER_RE.sub(r"\1[REDACTED]", text)
    redacted = _JWT_RE.sub("[REDACTED_JWT]", redacted)
    redacted = _API_KEY_RE.sub("[REDACTED_API_KEY]", redacted)
    redacted = _KV_SECRET_RE.sub(r"\1=[REDACTED]", redacted)
    redacted = _EMAIL_RE.sub(r"\1***@\2", redacted)
    return redacted


def redact_mapping(data: dict[str, Any]) -> dict[str, Any]:
    """Recursively redact sensitive keys and string values in structured log dictionaries."""
    cleaned: dict[str, Any] = {}
    for key, value in data.items():
        if key.lower() in _SENSITIVE_KEYS:
            cleaned[key] = "[REDACTED]"
        elif isinstance(value, dict):
            cleaned[key] = redact_mapping(value)
        elif isinstance(value, str):
            cleaned[key] = redact_sensitive_text(value)
        else:
            cleaned[key] = value
    return cleaned
