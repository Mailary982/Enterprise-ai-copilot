from __future__ import annotations

import re

_MATH_EXPR_RE = re.compile(r"^[\d\s+\-*/().%]+$")
_CALC_KEYWORDS_RE = re.compile(
    r"\b(?:calculate|compute|what is)\s+([\d\s+\-*/().%]+)\??$",
    re.IGNORECASE,
)

_SQL_HINTS = (
    "how many",
    "count of",
    "total amount",
    "sum of",
    "average response",
    "avg response",
    "refund_cases",
    "support_incidents",
    "project_risks",
    "last month",
    "occurred",
    "sla met",
    "breakdown by",
    "list all refunds",
    "list all incidents",
    "list all risks",
)

_RAG_HINTS = (
    "policy",
    "policies",
    "guideline",
    "procedure",
    "sla target",
    "allowance",
    "eligibility",
    "exception",
    "document",
    "according to",
    "compare",
    "what does",
)

_REPORT_HINTS = (
    "create a report",
    "generate a report",
    "project-risk report",
    "project risk report",
    "risk report",
    "summary report",
    "audit report",
)

_NOTIFICATION_HINTS = (
    "send email",
    "send the report",
    "send approved report",
    "send the approved report",
    "notify finance",
    "email finance",
    "send notification",
)
_NOTIFICATION_RE = re.compile(
    r"\b(?:send|email|forward|notify)\b.*\b(?:report|email|notification|finance)\b",
    re.IGNORECASE,
)


def classify_intent(question: str) -> str:
    """
    Deterministically classify user intent across approved copilot workflows.

    Routes:
      - "notification": external notification/email (requires human approval)
      - "report": structured report creation
      - "calculator": pure deterministic arithmetic
      - "mixed": combines policy/document reasoning with structured SQL data
      - "sql": structured analytics over approved business tables
      - "rag": document Q&A and cross-document reasoning (default)
    """
    q = question.strip()
    lowered = q.lower()

    if any(hint in lowered for hint in _NOTIFICATION_HINTS) or _NOTIFICATION_RE.search(q):
        return "notification"

    if any(hint in lowered for hint in _REPORT_HINTS):
        return "report"

    if _MATH_EXPR_RE.match(q) and any(op in q for op in "+-*/%"):
        return "calculator"

    calc_match = _CALC_KEYWORDS_RE.match(q)
    if calc_match and any(op in calc_match.group(1) for op in "+-*/%"):
        return "calculator"

    has_sql = any(hint in lowered for hint in _SQL_HINTS)
    has_rag = any(hint in lowered for hint in _RAG_HINTS)

    if has_sql and has_rag:
        return "mixed"

    if has_sql:
        return "sql"

    return "rag"


def extract_math_expression(question: str) -> str:
    """Extract arithmetic expression from a calculator query."""
    q = question.strip().rstrip("?").strip()
    calc_match = _CALC_KEYWORDS_RE.match(question.strip())
    if calc_match:
        return calc_match.group(1).strip()
    return q


def extract_email_recipient(question: str) -> str:
    """Extract recipient email from a notification request, defaulting to finance alias."""
    match = re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", question)
    if match:
        return match.group(0)
    if "finance" in question.lower():
        return "finance@enterprise.local"
    return "operations@enterprise.local"
