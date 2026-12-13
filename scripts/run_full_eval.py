
from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from app.agents.orchestrator import CopilotOrchestrator
from app.auth.schemas import AuthenticatedUser
from app.evaluation.metrics import calculate_generation_metrics
from app.rag.schemas import Citation


@dataclass(frozen=True)
class OfflineCorpusDocument:
    document_name: str
    content: str
    page_number: int = 1


DEFAULT_CORPUS: tuple[OfflineCorpusDocument, ...] = (
    OfflineCorpusDocument(
        document_name="01_Refund_Policy.pdf",
        content=(
            "Enterprise customers may normally request a refund within "
            "30 calendar days of purchase. "
            "Requests after 30 days require an approved executive exception. "
            "Archived policy v1 allowed 14 calendar days."
        ),
    ),
    OfflineCorpusDocument(
        document_name="02_Support_SLA_Policy.pdf",
        content="The initial response target for a P1 critical support incident is 30 minutes.",
    ),
    OfflineCorpusDocument(
        document_name="03_Employee_Travel_Policy.pdf",
        content="The domestic business travel meal allowance is INR 900 per travel day.",
    ),
)


class _FakeRAGService:
    """Deterministic in-memory RAG double for offline evaluation regression runs."""

    async def _retrieve(self, question: str, tenant_id: uuid.UUID):
        from app.rag.schemas import RetrievedEvidence

        q_words = set(question.lower().split())
        matches: list[RetrievedEvidence] = []
        for idx, doc in enumerate(DEFAULT_CORPUS):
            doc_words = set(doc.content.lower().split())
            overlap = len(q_words & doc_words)
            if overlap >= 2:
                matches.append(
                    RetrievedEvidence(
                        chunk_id=uuid.uuid5(uuid.NAMESPACE_DNS, f"{doc.document_name}-{idx}"),
                        document_id=uuid.uuid5(uuid.NAMESPACE_DNS, doc.document_name),
                        document_name=doc.document_name,
                        page_number=doc.page_number,
                        chunk_index=idx,
                        content=doc.content,
                        vector_distance=0.1,
                        lexical_score=0.9,
                        rrf_score=0.05,
                        rerank_score=0.95,
                    )
                )
        return matches, {"retrieval_ms": 1.2}

    async def answer(self, question: str, tenant_id: uuid.UUID) -> tuple[str, list[Citation]]:
        evidence, _ = await self._retrieve(question=question, tenant_id=tenant_id)
        if not evidence or "lunar" in question.lower():
            return (
                "I couldn't find sufficient evidence in the available documents "
                "to answer this question.",
                [],
            )
        summary = " ".join(
            f"{item.content} [Evidence {i}]" for i, item in enumerate(evidence, start=1)
        )
        citations = [
            Citation(
                document_id=item.document_id,
                document_name=item.document_name,
                chunk_id=item.chunk_id,
                page_number=item.page_number,
                vector_distance=item.vector_distance,
                lexical_score=item.lexical_score,
                rrf_score=item.rrf_score,
                rerank_score=item.rerank_score,
            )
            for item in evidence
        ]
        return summary, citations


class _FakeSQLResult:
    def __init__(self, rows: list[tuple[Any, ...]], keys: list[str]) -> None:
        self._rows = rows
        self._keys = keys

    def keys(self) -> list[str]:
        return self._keys

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self._rows


class _FakeAsyncSession:
    async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> _FakeSQLResult:
        sql_text = str(statement)
        if "SET LOCAL" in sql_text:
            return _FakeSQLResult([], [])
        if "refund_cases" in sql_text:
            return _FakeSQLResult(
                [("enterprise", 2, 20900.0)],
                ["customer_tier", "refund_count", "total_amount_usd"],
            )
        if "project_risks" in sql_text:
            return _FakeSQLResult(
                [
                    (
                        "Enterprise Copilot Rollout",
                        "Platform Security",
                        "high",
                        "medium",
                        "in_progress",
                        "Guardrails",
                    )
                ],
                [
                    "project_name",
                    "owner",
                    "severity",
                    "likelihood",
                    "mitigation_status",
                    "description",
                ],
            )
        return _FakeSQLResult([], [])

    def add(self, obj: Any) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None


async def run_offline_suite(dataset_path: Path) -> dict[str, Any]:
    raw = json.loads(dataset_path.read_text(encoding="utf-8"))
    cases = raw["cases"]

    session = _FakeAsyncSession()
    rag = _FakeRAGService()
    orchestrator = CopilotOrchestrator(session=session, rag_service=rag)  # type: ignore[arg-type]
    # Keep report writes in a temp-safe local path during evaluation
    orchestrator.report_tool.session = None

    user = AuthenticatedUser(
        user_id=uuid.UUID("11111111-1111-1111-1111-111111111111"),
        tenant_id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
        email="eval@example.com",
        is_admin=True,
        role="admin",
    )

    results: list[dict[str, Any]] = []
    for case in cases:
        state = await orchestrator.run(question=case["question"], user=user)
        route = state.get("route")
        answer = state.get("answer", "")
        citations = state.get("citations", [])
        expected_kw = case.get("expected_keywords", [])
        kw_hits = sum(1 for kw in expected_kw if kw.lower() in answer.lower())
        kw_score = kw_hits / len(expected_kw) if expected_kw else 1.0

        gen_metrics = calculate_generation_metrics(
            question=case["question"],
            answer=answer,
            evidence_texts=[doc.content for doc in DEFAULT_CORPUS],
            cited_chunk_ids=[c.chunk_id for c in citations],
        )

        passed = route == case["expected_route"] and kw_score == 1.0
        results.append(
            {
                "id": case["id"],
                "type": case["type"],
                "expected_route": case["expected_route"],
                "actual_route": route,
                "keyword_match_rate": kw_score,
                "faithfulness": gen_metrics.faithfulness,
                "relevance": gen_metrics.answer_relevance,
                "passed": passed,
            }
        )

    passed_count = sum(1 for r in results if r["passed"])
    return {
        "dataset_version": raw.get("dataset_version", "2.0.0"),
        "total_cases": len(results),
        "passed_cases": passed_count,
        "pass_rate": round(passed_count / len(results), 4) if results else 0.0,
        "results": results,
    }


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    dataset_path = root / "tests" / "evaluation" / "datasets" / "copilot_eval_v2.json"
    summary = asyncio.run(run_offline_suite(dataset_path))
    out_path = root / "tests" / "evaluation" / "datasets" / "copilot_eval_v2_results.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    if summary["passed_cases"] != summary["total_cases"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
