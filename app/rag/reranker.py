from typing import Protocol

from app.rag.schemas import RetrievedEvidence


class Reranker(Protocol):

    async def rerank(
        self,
        query: str,
        evidence: list[RetrievedEvidence],
        top_k: int,
    ) -> list[RetrievedEvidence]:
        ...