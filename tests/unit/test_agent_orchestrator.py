from __future__ import annotations

import uuid
from typing import Any

import pytest

from app.agents.orchestrator import CopilotOrchestrator
from app.agents.router import classify_intent
from app.auth.schemas import AuthenticatedUser
from app.rag.schemas import Citation, RetrievedEvidence

TENANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
USER_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")


class _StubRAGService:
    async def _retrieve(self, question: str, tenant_id: uuid.UUID):
        evidence = [
            RetrievedEvidence(
                chunk_id=uuid.uuid4(),
                document_id=uuid.uuid4(),
                document_name="01_Refund_Policy.pdf",
                page_number=1,
                chunk_index=0,
                content="Enterprise refunds are eligible within 30 calendar days.",
                vector_distance=0.1,
                lexical_score=0.9,
                rrf_score=0.04,
                rerank_score=0.95,
            )
        ]
        return evidence, {"retrieval_ms": 1.0}

    async def answer(self, question: str, tenant_id: uuid.UUID):
        return (
            "Enterprise refunds are eligible within 30 calendar days [Evidence 1].",
            [
                Citation(
                    document_id=uuid.uuid4(),
                    document_name="01_Refund_Policy.pdf",
                    chunk_id=uuid.uuid4(),
                    page_number=1,
                    vector_distance=0.1,
                    lexical_score=0.9,
                    rrf_score=0.04,
                    rerank_score=0.95,
                )
            ],
        )


class _FakeResult:
    def __init__(self, rows: list[tuple[Any, ...]], keys: list[str]) -> None:
        self._rows = rows
        self._keys = keys

    def keys(self) -> list[str]:
        return self._keys

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self._rows


class _FakeSession:
    async def execute(self, stmt: Any, params: dict[str, Any] | None = None):
        sql = str(stmt)
        if "SET LOCAL" in sql:
            return _FakeResult([], [])
        return _FakeResult(
            [("enterprise", 4, 24000.0)],
            ["customer_tier", "refund_count", "total_amount_usd"],
        )


def test_intent_classifier_routes() -> None:
    assert classify_intent("What is the enterprise refund policy?") == "rag"
    assert classify_intent("How many enterprise refunds occurred last month?") == "sql"
    assert classify_intent("What refund policy applies and how many cases occurred?") == "mixed"
    assert classify_intent("Create a project-risk report.") == "report"
    assert classify_intent("Send the approved report to finance.") == "notification"
    assert classify_intent("Calculate 125 * 4 + 10") == "calculator"


@pytest.mark.asyncio
async def test_orchestrator_calculator_route() -> None:
    user = AuthenticatedUser(user_id=USER_ID, tenant_id=TENANT_ID, email="u@e.com", role="viewer")
    orch = CopilotOrchestrator(session=None, rag_service=_StubRAGService())  # type: ignore[arg-type]
    state = await orch.run(question="What is 25 * 4 + 50?", user=user)
    assert state["route"] == "calculator"
    assert "150" in state["answer"]


@pytest.mark.asyncio
async def test_orchestrator_sql_and_mixed_routes() -> None:
    user = AuthenticatedUser(user_id=USER_ID, tenant_id=TENANT_ID, email="a@e.com", role="analyst")
    orch = CopilotOrchestrator(
        session=_FakeSession(),  # type: ignore[arg-type]
        rag_service=_StubRAGService(),  # type: ignore[arg-type]
    )

    sql_state = await orch.run(
        question="How many enterprise refunds occurred last month?",
        user=user,
    )
    assert sql_state["route"] == "sql"
    assert "refund_count=4" in sql_state["answer"]

    mixed_state = await orch.run(
        question="What refund policy applies and how many cases occurred?",
        user=user,
    )
    assert mixed_state["route"] == "mixed"
    assert "Document Evidence" in mixed_state["answer"]
    assert "Structured Analytics" in mixed_state["answer"]
    assert len(mixed_state["citations"]) == 1


@pytest.mark.asyncio
async def test_orchestrator_notification_requires_approval(tmp_path) -> None:
    user = AuthenticatedUser(user_id=USER_ID, tenant_id=TENANT_ID, email="o@e.com", role="operator")
    orch = CopilotOrchestrator(session=None, rag_service=_StubRAGService())  # type: ignore[arg-type]
    state = await orch.run(question="Send the approved report to finance@acme.com", user=user)
    assert state["route"] == "notification"
    assert state["approval_status"] == "pending_approval"
    assert state["approval_request_id"] is not None
