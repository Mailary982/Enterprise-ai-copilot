from __future__ import annotations

import uuid

import pytest

from app.evaluation.rag_adapter import (
    RAGEvaluationAdapter,
)
from app.evaluation.schemas import (
    EvaluationCase,
)
from app.rag.schemas import (
    Citation,
    RetrievedEvidence,
)


TENANT_ID = uuid.UUID(
    "00000000-0000-0000-0000-000000000001"
)

CHUNK_1 = uuid.UUID(
    "00000000-0000-0000-0000-000000000001"
)

CHUNK_2 = uuid.UUID(
    "00000000-0000-0000-0000-000000000002"
)


class FakeReranker:
    def __init__(self) -> None:
        self.calls: list[
            tuple[str, int, int]
        ] = []

    async def rerank(
        self,
        query: str,
        evidence: list[RetrievedEvidence],
        top_k: int,
    ) -> list[RetrievedEvidence]:

        self.calls.append(
            (
                query,
                len(evidence),
                top_k,
            )
        )

        return evidence


class FakeRAGService:
    def __init__(self) -> None:
        self.reranker = FakeReranker()

        self.answer_calls: list[
            tuple[str, uuid.UUID]
        ] = []

        self.evidence = [
            RetrievedEvidence(
                chunk_id=CHUNK_1,
                document_id=uuid.uuid4(),
                document_name="policy.pdf",
                page_number=1,
                chunk_index=0,
                content="First evidence",
                vector_distance=0.1,
                lexical_score=0.8,
                rrf_score=0.03,
                rerank_score=0.9,
            ),
            RetrievedEvidence(
                chunk_id=CHUNK_2,
                document_id=uuid.uuid4(),
                document_name="policy.pdf",
                page_number=2,
                chunk_index=1,
                content="Second evidence",
                vector_distance=0.2,
                lexical_score=0.7,
                rrf_score=0.02,
                rerank_score=0.8,
            ),
        ]

    async def answer(
        self,
        question: str,
        tenant_id: uuid.UUID,
    ) -> tuple[str, list[Citation]]:

        self.answer_calls.append(
            (
                question,
                tenant_id,
            )
        )

        reranked = await self.reranker.rerank(
            query=question,
            evidence=self.evidence,
            top_k=5,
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
            for item in reranked[:1]
        ]

        return (
            "Answer [Evidence 1].",
            citations,
        )


@pytest.mark.asyncio
async def test_adapter_executes_real_rag_answer_path():

    service = FakeRAGService()

    adapter = RAGEvaluationAdapter(
        rag_service=service,
        tenant_id=TENANT_ID,
    )

    case = EvaluationCase(
        case_id="case_001",
        question="What is the policy?",
        expected_chunk_ids=frozenset(
            {CHUNK_1}
        ),
        expected_citations=frozenset(
            {CHUNK_1}
        ),
    )

    observation = await adapter(case)

    assert service.answer_calls == [
        (
            "What is the policy?",
            TENANT_ID,
        )
    ]

    assert observation.retrieved_chunk_ids == [
        CHUNK_1,
        CHUNK_2,
    ]

    assert observation.cited_chunk_ids == [
        CHUNK_1,
    ]


@pytest.mark.asyncio
async def test_adapter_restores_original_reranker():

    service = FakeRAGService()

    original_reranker = service.reranker

    adapter = RAGEvaluationAdapter(
        rag_service=service,
        tenant_id=TENANT_ID,
    )

    case = EvaluationCase(
        case_id="case_002",
        question="Question",
        expected_chunk_ids=frozenset(
            {CHUNK_1}
        ),
        expected_citations=frozenset(
            {CHUNK_1}
        ),
    )

    await adapter(case)

    assert service.reranker is original_reranker


@pytest.mark.asyncio
async def test_adapter_restores_reranker_when_answer_fails():

    class FailingRAGService(FakeRAGService):
        async def answer(
            self,
            question: str,
            tenant_id: uuid.UUID,
        ) -> tuple[str, list[Citation]]:

            raise RuntimeError(
                "Simulated RAG failure"
            )

    service = FailingRAGService()

    original_reranker = service.reranker

    adapter = RAGEvaluationAdapter(
        rag_service=service,
        tenant_id=TENANT_ID,
    )

    case = EvaluationCase(
        case_id="case_003",
        question="Question",
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated RAG failure",
    ):
        await adapter(case)

    assert service.reranker is original_reranker