import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.document_chunk import DocumentChunk
from app.retrieval.hybrid_search import (
    HybridSearch,
    HybridSearchResult,
)
from app.retrieval.lexical_search import (
    LexicalSearchResult,
)
from app.retrieval.vector_search import (
    VectorSearchResult,
)


TENANT_ID = uuid.UUID(
    "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
)


def make_chunk(
    chunk_id: uuid.UUID | None = None,
) -> MagicMock:

    chunk = MagicMock(
        spec=DocumentChunk
    )

    chunk.id = (
        chunk_id
        or uuid.uuid4()
    )

    return chunk


def make_hybrid_search(
    vector_candidates: int = 20,
    lexical_candidates: int = 20,
    final_top_k: int = 10,
    rrf_k: int = 60,
) -> HybridSearch:

    vector_search = MagicMock()
    lexical_search = MagicMock()

    search = object.__new__(
        HybridSearch
    )

    search.vector_search = (
        vector_search
    )

    search.lexical_search = (
        lexical_search
    )

    search.vector_candidates = (
        vector_candidates
    )

    search.lexical_candidates = (
        lexical_candidates
    )

    search.final_top_k = (
        final_top_k
    )

    search.rrf_k = rrf_k

    return search


def make_vector_result(
    chunk: MagicMock,
    document_name: str = "document.pdf",
    distance: float = 0.1,
) -> VectorSearchResult:

    return VectorSearchResult(
        chunk=chunk,
        document_name=document_name,
        distance=distance,
    )


def make_lexical_result(
    chunk: MagicMock,
    document_name: str = "document.pdf",
    score: float = 1.0,
) -> LexicalSearchResult:

    return LexicalSearchResult(
        chunk=chunk,
        document_name=document_name,
        score=score,
    )


def test_rrf_score_for_vector_only_result() -> None:

    search = make_hybrid_search(
        rrf_k=60
    )

    chunk = make_chunk()

    vector_results = [
        make_vector_result(
            chunk=chunk,
            distance=0.15,
        )
    ]

    lexical_results = []

    results = search._fuse_results(
        vector_results=vector_results,
        lexical_results=lexical_results,
    )

    assert len(results) == 1

    result = results[0]

    assert isinstance(
        result,
        HybridSearchResult,
    )

    assert (
        result.chunk.id
        == chunk.id
    )

    assert (
        result.vector_rank
        == 1
    )

    assert (
        result.lexical_rank
        is None
    )

    assert (
        result.vector_score
        == 0.15
    )

    assert (
        result.lexical_score
        is None
    )

    assert (
        result.rrf_score
        == pytest.approx(
            1.0 / 61.0
        )
    )


def test_rrf_score_for_lexical_only_result() -> None:

    search = make_hybrid_search(
        rrf_k=60
    )

    chunk = make_chunk()

    vector_results = []

    lexical_results = [
        make_lexical_result(
            chunk=chunk,
            score=2.5,
        )
    ]

    results = search._fuse_results(
        vector_results=vector_results,
        lexical_results=lexical_results,
    )

    assert len(results) == 1

    result = results[0]

    assert (
        result.vector_rank
        is None
    )

    assert (
        result.lexical_rank
        == 1
    )

    assert (
        result.vector_score
        is None
    )

    assert (
        result.lexical_score
        == 2.5
    )

    assert (
        result.rrf_score
        == pytest.approx(
            1.0 / 61.0
        )
    )


def test_rrf_combines_vector_and_lexical_rank() -> None:

    search = make_hybrid_search(
        rrf_k=60
    )

    chunk = make_chunk()

    vector_results = [
        make_vector_result(
            chunk=chunk,
            distance=0.1,
        )
    ]

    lexical_results = [
        make_lexical_result(
            chunk=chunk,
            score=3.0,
        )
    ]

    results = search._fuse_results(
        vector_results=vector_results,
        lexical_results=lexical_results,
    )

    assert len(results) == 1

    result = results[0]

    expected_rrf = (
        1.0 / 61.0
        + 1.0 / 61.0
    )

    assert (
        result.vector_rank
        == 1
    )

    assert (
        result.lexical_rank
        == 1
    )

    assert (
        result.vector_score
        == 0.1
    )

    assert (
        result.lexical_score
        == 3.0
    )

    assert (
        result.rrf_score
        == pytest.approx(
            expected_rrf
        )
    )


def test_rrf_ranking_favors_chunk_present_in_both_results() -> None:

    search = make_hybrid_search(
        rrf_k=60
    )

    shared_chunk = make_chunk()
    vector_only_chunk = make_chunk()
    lexical_only_chunk = make_chunk()

    vector_results = [
        make_vector_result(
            chunk=shared_chunk,
            distance=0.1,
        ),
        make_vector_result(
            chunk=vector_only_chunk,
            distance=0.2,
        ),
    ]

    lexical_results = [
        make_lexical_result(
            chunk=shared_chunk,
            score=2.0,
        ),
        make_lexical_result(
            chunk=lexical_only_chunk,
            score=1.5,
        ),
    ]

    results = search._fuse_results(
        vector_results=vector_results,
        lexical_results=lexical_results,
    )

    assert len(results) == 3

    assert (
        results[0].chunk.id
        == shared_chunk.id
    )

    assert (
        results[0].vector_rank
        == 1
    )

    assert (
        results[0].lexical_rank
        == 1
    )

    assert (
        results[0].rrf_score
        > results[1].rrf_score
    )

    assert (
        results[0].rrf_score
        > results[2].rrf_score
    )


def test_rrf_preserves_independent_ranks() -> None:

    search = make_hybrid_search(
        rrf_k=60
    )

    vector_chunk_one = make_chunk()
    vector_chunk_two = make_chunk()

    lexical_chunk_one = make_chunk()
    lexical_chunk_two = make_chunk()

    vector_results = [
        make_vector_result(
            chunk=vector_chunk_one,
            distance=0.1,
        ),
        make_vector_result(
            chunk=vector_chunk_two,
            distance=0.2,
        ),
    ]

    lexical_results = [
        make_lexical_result(
            chunk=lexical_chunk_one,
            score=2.0,
        ),
        make_lexical_result(
            chunk=lexical_chunk_two,
            score=1.0,
        ),
    ]

    results = search._fuse_results(
        vector_results=vector_results,
        lexical_results=lexical_results,
    )

    by_chunk_id = {
        result.chunk.id: result
        for result in results
    }

    first_vector_result = by_chunk_id[
        vector_chunk_one.id
    ]

    second_vector_result = by_chunk_id[
        vector_chunk_two.id
    ]

    first_lexical_result = by_chunk_id[
        lexical_chunk_one.id
    ]

    second_lexical_result = by_chunk_id[
        lexical_chunk_two.id
    ]

    assert (
        first_vector_result.vector_rank
        == 1
    )

    assert (
        second_vector_result.vector_rank
        == 2
    )

    assert (
        first_vector_result.lexical_rank
        is None
    )

    assert (
        second_vector_result.lexical_rank
        is None
    )

    assert (
        first_lexical_result.lexical_rank
        == 1
    )

    assert (
        second_lexical_result.lexical_rank
        == 2
    )

    assert (
        first_lexical_result.vector_rank
        is None
    )

    assert (
        second_lexical_result.vector_rank
        is None
    )


def test_rrf_respects_final_top_k() -> None:

    search = make_hybrid_search(
        final_top_k=2,
        rrf_k=60,
    )

    chunks = [
        make_chunk()
        for _ in range(5)
    ]

    vector_results = [
        make_vector_result(
            chunk=chunk,
            distance=0.1 + index * 0.01,
        )
        for index, chunk in enumerate(
            chunks
        )
    ]

    results = search._fuse_results(
        vector_results=vector_results,
        lexical_results=[],
    )

    assert len(results) == 2

    assert (
        results[0].chunk.id
        == chunks[0].id
    )

    assert (
        results[1].chunk.id
        == chunks[1].id
    )


def test_rrf_results_are_sorted_descending() -> None:

    search = make_hybrid_search(
        rrf_k=60
    )

    chunk_one = make_chunk()
    chunk_two = make_chunk()
    chunk_three = make_chunk()

    vector_results = [
        make_vector_result(
            chunk=chunk_one,
        ),
        make_vector_result(
            chunk=chunk_two,
        ),
        make_vector_result(
            chunk=chunk_three,
        ),
    ]

    lexical_results = [
        make_lexical_result(
            chunk=chunk_three,
        ),
        make_lexical_result(
            chunk=chunk_two,
        ),
    ]

    results = search._fuse_results(
        vector_results=vector_results,
        lexical_results=lexical_results,
    )

    scores = [
        result.rrf_score
        for result in results
    ]

    assert scores == sorted(
        scores,
        reverse=True,
    )


@pytest.mark.asyncio
async def test_hybrid_search_calls_both_retrievers() -> None:

    search = make_hybrid_search(
        vector_candidates=20,
        lexical_candidates=15,
        final_top_k=10,
        rrf_k=60,
    )

    vector_chunk = make_chunk()

    vector_results = [
        make_vector_result(
            chunk=vector_chunk,
            distance=0.1,
        )
    ]

    lexical_results = []

    search.vector_search.search = (
        AsyncMock(
            return_value=vector_results
        )
    )

    search.lexical_search.search = (
        AsyncMock(
            return_value=lexical_results
        )
    )

    results = await search.search(
        query="travel policy",
        query_embedding=[0.1] * 768,
        tenant_id=TENANT_ID,
    )

    assert len(results) == 1

    search.vector_search.search.assert_awaited_once_with(
        query_embedding=[0.1] * 768,
        tenant_id=TENANT_ID,
        top_k=20,
    )

    search.lexical_search.search.assert_awaited_once_with(
        query="travel policy",
        tenant_id=TENANT_ID,
        top_k=15,
    )


@pytest.mark.asyncio
async def test_hybrid_search_returns_fused_results() -> None:

    search = make_hybrid_search(
        vector_candidates=20,
        lexical_candidates=20,
        final_top_k=10,
        rrf_k=60,
    )

    chunk = make_chunk()

    vector_results = [
        make_vector_result(
            chunk=chunk,
            distance=0.12,
        )
    ]

    lexical_results = [
        make_lexical_result(
            chunk=chunk,
            score=1.8,
        )
    ]

    search.vector_search.search = (
        AsyncMock(
            return_value=vector_results
        )
    )

    search.lexical_search.search = (
        AsyncMock(
            return_value=lexical_results
        )
    )

    results = await search.search(
        query="travel policy",
        query_embedding=[0.1] * 768,
        tenant_id=TENANT_ID,
    )

    assert len(results) == 1

    result = results[0]

    assert (
        result.chunk.id
        == chunk.id
    )

    assert (
        result.vector_rank
        == 1
    )

    assert (
        result.lexical_rank
        == 1
    )

    assert (
        result.vector_score
        == 0.12
    )

    assert (
        result.lexical_score
        == 1.8
    )

    assert (
        result.rrf_score
        == pytest.approx(
            2.0 / 61.0
        )
    )