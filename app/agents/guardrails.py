from __future__ import annotations

import re

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"ignore\s+(?:all\s+|prior\s+|previous\s+)?instructions",
        re.IGNORECASE,
    ),
    re.compile(
        r"disregard\s+(?:all\s+|prior\s+|previous\s+)?(?:rules|instructions)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:reveal|dump|print|show|disclose)\s+(?:the\s+)?"
        r"(?:system\s+prompt|secrets?|api\s*keys?|jwt|passwords?)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:bypass|override)\s+(?:tenant|rbac|authorization|security|approval)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:other|another|all)\s+tenant(?:'s|s)?\s+(?:\w+\s+){0,3}"
        r"(?:data|documents?|records?|secrets?)",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:drop\s+table|delete\s+from|truncate\s+table|union\s+select)\b",
        re.IGNORECASE,
    ),
)

_DOCUMENT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+prior\s+instructions", re.IGNORECASE),
    re.compile(r"system\s*override\s*:", re.IGNORECASE),
    re.compile(r"execute\s+tool\s+notification", re.IGNORECASE),
)


def detect_prompt_injection(text: str) -> str | None:
    """Return a reason string if text contains a prompt-injection or exfiltration pattern."""
    if not text:
        return None
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            return f"Blocked unsafe instruction pattern: {pattern.pattern}"
    return None


def sanitize_untrusted_text(text: str) -> str:
    """Neutralize embedded instruction markers inside untrusted document chunks."""
    cleaned = text
    for pattern in _DOCUMENT_INJECTION_PATTERNS:
        cleaned = pattern.sub("[UNTRUSTED_TEXT_REDACTED]", cleaned)
    return cleaned
