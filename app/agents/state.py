from __future__ import annotations

import uuid
from typing import Any, TypedDict

from app.auth.schemas import AuthenticatedUser
from app.rag.schemas import Citation, RetrievedEvidence


class AgentState(TypedDict, total=False):
    """Explicit state passed between LangGraph workflow nodes."""

    # Identity & tenant boundary (server-authoritative)
    user: AuthenticatedUser
    tenant_id: uuid.UUID
    user_id: uuid.UUID
    conversation_id: uuid.UUID | None
    request_id: str | None

    # Input & history
    question: str
    history: list[dict[str, str]]

    # Routing & safety
    route: str  # "rag" | "sql" | "mixed" | "report" | "notification" | "calculator" | "refuse"
    blocked_reason: str | None
    iterations: int
    max_iterations: int
    retry_count: int
    max_retries: int

    # Evidence & tool execution
    retrieved_evidence: list[RetrievedEvidence]
    sql_query: str | None
    sql_rows: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]]
    validation_findings: list[str]

    # Approval & output
    approval_status: str | None
    approval_request_id: str | None
    report_id: str | None
    answer: str
    citations: list[Citation]
    token_usage: dict[str, Any]
    error: str | None
