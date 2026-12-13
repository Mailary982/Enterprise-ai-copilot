from __future__ import annotations

import uuid
from typing import Any

from app.evaluation.runner import EvaluationObservation
from app.evaluation.schemas import EvaluationCase
from app.rag.schemas import RetrievedEvidence


class _RerankerCaptureProxy:
    """
    Transparently wraps the real RAG reranker.

    It records the final evidence returned by the reranker
    while delegating the actual reranking operation unchanged.
    """

    def __init__(
        self,
        original_reranker: Any,
    ) -> None:
        self.original_reranker = original_reranker

        self.retrieved_chunk_ids: list[
            uuid.UUID
        ] = []

    async def rerank(
        self,
        query: str,
        evidence: list[RetrievedEvidence],
        top_k: int,
    ) -> list[RetrievedEvidence]:

        reranked = await self.original_reranker.rerank(
            query=query,
            evidence=evidence,
            top_k=top_k,
        )

        self.retrieved_chunk_ids = [
            item.chunk_id
            for item in reranked
        ]

        return reranked


class RAGEvaluationAdapter:
    """
    Full RAG evaluation adapter.

    Executes the normal RAGService.answer() path and captures:
      - final retrieved chunk IDs
      - cited chunk IDs

    This adapter is retained for generation/citation evaluation.
    """

    def __init__(
        self,
        rag_service: Any,
        tenant_id: uuid.UUID,
    ) -> None:
        self.rag_service = rag_service
        self.tenant_id = tenant_id

    async def __call__(
        self,
        case: EvaluationCase,
    ) -> EvaluationObservation:

        original_reranker = (
            self.rag_service.reranker
        )

        capture_proxy = _RerankerCaptureProxy(
            original_reranker
        )

        self.rag_service.reranker = capture_proxy

        try:
            _, citations = (
                await self.rag_service.answer(
                    question=case.question,
                    tenant_id=self.tenant_id,
                )
            )

        finally:
            self.rag_service.reranker = (
                original_reranker
            )

        cited_chunk_ids = [
            citation.chunk_id
            for citation in citations
        ]

        return EvaluationObservation(
            retrieved_chunk_ids=(
                capture_proxy.retrieved_chunk_ids
            ),
            cited_chunk_ids=cited_chunk_ids,
        )


class RAGRetrievalEvaluationAdapter:
    """
    Retrieval-only adapter.

    Executes RAGService's private retrieval pipeline directly
    and intentionally does NOT execute answer generation.

    This allows retrieval quality to be evaluated even when
    Gemini answer generation is unavailable.
    """

    def __init__(
        self,
        rag_service: Any,
        tenant_id: uuid.UUID,
    ) -> None:
        self.rag_service = rag_service
        self.tenant_id = tenant_id

    async def __call__(
        self,
        case: EvaluationCase,
    ) -> EvaluationObservation:

        original_reranker = (
            self.rag_service.reranker
        )

        capture_proxy = _RerankerCaptureProxy(
            original_reranker
        )

        self.rag_service.reranker = capture_proxy

        try:
            await self.rag_service._retrieve(
                question=case.question,
                tenant_id=self.tenant_id,
            )

        finally:
            self.rag_service.reranker = (
                original_reranker
            )

        return EvaluationObservation(
            retrieved_chunk_ids=(
                capture_proxy.retrieved_chunk_ids
            ),
            cited_chunk_ids=[],
        )