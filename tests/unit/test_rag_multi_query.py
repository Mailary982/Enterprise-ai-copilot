import uuid
from dataclasses import dataclass
from types import SimpleNamespace

import pytest

from app.rag.query_decomposer import DecomposedQuery
from app.rag.schemas import RetrievedEvidence
from app.rag.service import RAGService


@dataclass
class FakeHybridSearchResult:

    chunk: object
    document_name: str
    rrf_score: float

    vector_rank: int | None = None
    lexical_rank: int | None = None
    vector_score: float | None = None
    lexical_score: float | None = None


class FakeEmbeddingProvider:

    def __init__(self) -> None:

        self.queries: list[str] = []

    async def embed(
        self,
        text: str,
    ) -> list[float]:

        self.queries.append(text)

        return [0.1, 0.2, 0.3]


class FakeQueryDecomposer:

    async def decompose(
        self,
        question: str,
    ) -> list[DecomposedQuery]:

        return [
            DecomposedQuery(
                query=(
                    "What is the P1 support response "
                    "target?"
                )
            ),
            DecomposedQuery(
                query=(
                    "What is the domestic meal "
                    "allowance?"
                )
            ),
        ]


class FakeHybridSearch:

    def __init__(self) -> None:

        self.calls: list[str] = []

        self.chunk_a = SimpleNamespace(
            id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            content=(
                "P1 response target is 30 minutes."
            ),
            chunk_index=0,
            chunk_metadata={
                "page_number": 1,
            },
        )

        self.chunk_b = SimpleNamespace(
            id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            content=(
                "Domestic meal allowance is "
                "INR 900 per day."
            ),
            chunk_index=0,
            chunk_metadata={
                "page_number": 1,
            },
        )

    async def search(
        self,
        query: str,
        query_embedding: list[float],
        tenant_id: uuid.UUID,
    ) -> list[FakeHybridSearchResult]:

        self.calls.append(query)

        if len(self.calls) == 1:

            return [
                FakeHybridSearchResult(
                    chunk=self.chunk_a,
                    document_name=(
                        "02_Support_SLA_Policy.pdf"
                    ),
                    rrf_score=0.05,
                    vector_rank=1,
                    lexical_rank=1,
                    vector_score=0.2,
                    lexical_score=1.0,
                )
            ]

        return [
            FakeHybridSearchResult(
                chunk=self.chunk_b,
                document_name=(
                    "03_Employee_Travel_Policy.pdf"
                ),
                rrf_score=0.04,
                vector_rank=1,
                lexical_rank=1,
                vector_score=0.3,
                lexical_score=1.0,
            )
        ]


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

        return sorted(
            evidence,
            key=lambda item: item.rrf_score,
            reverse=True,
        )[:top_k]


class FakeLLM:

    async def generate(
        self,
        prompt: str,
    ) -> str:

        return (
            "The P1 response target is 30 minutes "
            "[Evidence 1]. The domestic meal allowance "
            "is INR 900 per day [Evidence 2]."
        )


def create_service() -> RAGService:

    service = object.__new__(
        RAGService
    )

    service.embedding_provider = (
        FakeEmbeddingProvider()
    )

    service.llm = FakeLLM()

    service.query_decomposer = (
        FakeQueryDecomposer()
    )

    service.hybrid_search = (
        FakeHybridSearch()
    )

    service.reranker = (
        FakeReranker()
    )

    service.rerank_top_k = 5

    service.max_context_chunks = 5

    return service


@pytest.mark.asyncio
async def test_multi_query_retrieval() -> None:

    service = create_service()

    tenant_id = uuid.uuid4()

    answer, citations = (
        await service.answer(
            question=(
                "What is the P1 support response "
                "target and what is the domestic "
                "meal allowance?"
            ),
            tenant_id=tenant_id,
        )
    )

    assert "30 minutes" in answer

    assert "INR 900" in answer

    assert len(citations) == 2

    document_names = {
        citation.document_name
        for citation in citations
    }

    assert document_names == {
        "02_Support_SLA_Policy.pdf",
        "03_Employee_Travel_Policy.pdf",
    }


@pytest.mark.asyncio
async def test_each_decomposed_query_is_embedded() -> None:

    service = create_service()

    tenant_id = uuid.uuid4()

    await service.answer(
        question=(
            "What is the P1 support response "
            "target and what is the domestic "
            "meal allowance?"
        ),
        tenant_id=tenant_id,
    )

    embedding_provider = (
        service.embedding_provider
    )

    assert embedding_provider.queries == [
        "What is the P1 support response target?",
        "What is the domestic meal allowance?",
    ]


@pytest.mark.asyncio
async def test_each_query_is_retrieved_independently() -> None:

    service = create_service()

    tenant_id = uuid.uuid4()

    await service.answer(
        question=(
            "What is the P1 support response "
            "target and what is the domestic "
            "meal allowance?"
        ),
        tenant_id=tenant_id,
    )

    hybrid_search = (
        service.hybrid_search
    )

    assert len(hybrid_search.calls) == 2

    assert hybrid_search.calls == [
        "What is the P1 support response target?",
        "What is the domestic meal allowance?",
    ]


@pytest.mark.asyncio
async def test_duplicate_chunks_are_removed() -> None:

    service = create_service()

    duplicate_chunk = (
        service.hybrid_search.chunk_a
    )

    original_search = (
        service.hybrid_search.search
    )

    async def search_with_duplicate(
        query: str,
        query_embedding: list[float],
        tenant_id: uuid.UUID,
    ) -> list[FakeHybridSearchResult]:

        results = await original_search(
            query=query,
            query_embedding=query_embedding,
            tenant_id=tenant_id,
        )

        if results:

            results.append(
                FakeHybridSearchResult(
                    chunk=duplicate_chunk,
                    document_name=(
                        "02_Support_SLA_Policy.pdf"
                    ),
                    rrf_score=0.05,
                    vector_rank=1,
                    lexical_rank=1,
                    vector_score=0.2,
                    lexical_score=1.0,
                )
            )

        return results

    service.hybrid_search.search = (
        search_with_duplicate
    )

    tenant_id = uuid.uuid4()

    answer, citations = (
        await service.answer(
            question=(
                "What is the P1 support response "
                "target and what is the domestic "
                "meal allowance?"
            ),
            tenant_id=tenant_id,
        )
    )

    assert len(citations) == 2

    citation_chunk_ids = [
        citation.chunk_id
        for citation in citations
    ]

    assert len(
        citation_chunk_ids
    ) == len(
        set(citation_chunk_ids)
    )


@pytest.mark.asyncio
async def test_reranker_receives_all_unique_evidence() -> None:

    service = create_service()

    tenant_id = uuid.uuid4()

    await service.answer(
        question=(
            "What is the P1 support response "
            "target and what is the domestic "
            "meal allowance?"
        ),
        tenant_id=tenant_id,
    )

    reranker = service.reranker

    assert reranker.calls == [
        (
            "What is the P1 support response "
            "target and what is the domestic "
            "meal allowance?",
            2,
            5,
        )
    ]