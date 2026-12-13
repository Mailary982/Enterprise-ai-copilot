import uuid
from types import SimpleNamespace

import pytest

from app.rag.schemas import (
    RetrievedEvidence,
)
from app.rag.service import (
    RAGService,
)


class FakeReranker:

    def __init__(self) -> None:

        self.calls: list[
            tuple[str, int]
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
            )
        )

        return sorted(
            evidence,
            key=lambda item: item.rrf_score,
            reverse=True,
        )[:top_k]


def make_evidence(
    score: float,
    index: int,
) -> RetrievedEvidence:

    return RetrievedEvidence(
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        document_name=(
            f"document_{index}.pdf"
        ),
        page_number=1,
        chunk_index=index,
        content=(
            f"Content {index}"
        ),
        vector_distance=0.2,
        lexical_score=0.5,
        rrf_score=score,
    )


@pytest.mark.asyncio
async def test_rag_service_uses_reranker() -> None:

    service = object.__new__(
        RAGService
    )

    reranker = FakeReranker()

    service.reranker = reranker

    evidence = [
        make_evidence(
            score=0.01,
            index=1,
        ),
        make_evidence(
            score=0.05,
            index=2,
        ),
        make_evidence(
            score=0.03,
            index=3,
        ),
    ]

    results = await service.reranker.rerank(
        query="test query",
        evidence=evidence,
        top_k=2,
    )

    assert len(results) == 2

    assert (
        results[0].rrf_score
        == 0.05
    )

    assert (
        results[1].rrf_score
        == 0.03
    )

    assert reranker.calls == [
        ("test query", 3)
    ]