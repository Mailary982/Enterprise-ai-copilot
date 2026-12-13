from __future__ import annotations

import time
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.rbac import Permission
from app.auth.schemas import AuthenticatedUser
from app.rag.schemas import RetrievedEvidence
from app.rag.service import RAGService
from app.tools.base import BaseTool, ToolResult, compute_input_hash


class DocumentSearchTool(BaseTool):
    """Tenant-scoped hybrid RAG document retrieval tool."""

    name = "document_search"
    description = "Search authorized organizational documents using hybrid retrieval and reranking."
    risk_level = "low"
    required_permission = Permission.TOOL_DOCUMENT_SEARCH
    requires_approval = False

    def __init__(
        self,
        session: AsyncSession,
        rag_service: RAGService | None = None,
    ) -> None:
        self.session = session
        self.rag_service = rag_service or RAGService(session=session)

    async def execute(
        self,
        user: AuthenticatedUser,
        query: str,
    ) -> tuple[ToolResult, list[RetrievedEvidence], dict[str, float]]:
        start = time.perf_counter()
        input_hash = compute_input_hash({"query": query, "tenant_id": str(user.tenant_id)})
        self.authorize(user)

        evidence, metrics = await self.rag_service._retrieve(
            question=query,
            tenant_id=user.tenant_id,
        )
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

        serialized_evidence: list[dict[str, Any]] = [
            {
                "chunk_id": str(item.chunk_id),
                "document_id": str(item.document_id),
                "document_name": item.document_name,
                "page_number": item.page_number,
                "rrf_score": item.rrf_score,
                "rerank_score": item.rerank_score,
                "snippet": item.content[:300],
            }
            for item in evidence
        ]

        result = ToolResult(
            tool_name=self.name,
            status="success",
            summary=f"Retrieved {len(evidence)} evidence chunks.",
            data={"evidence_count": len(evidence), "evidence": serialized_evidence},
            latency_ms=latency_ms,
            input_hash=input_hash,
        )
        return result, evidence, metrics
