import uuid

import pytest

from app.rag.baseline_reranker import (
    BaselineReranker,
)
from app.rag.schemas import (
    RetrievedEvidence,
)


def make_evidence(
    rrf_score: float,
    chunk_index: int = 0,
) -> RetrievedEvidence:

    return RetrievedEvidence(
        document_id=uuid.uuid4(),
        document_name="test.pdf",
        chunk_id=uuid.uuid4(),
        chunk_index=chunk_index,
        content="Test evidence content.",
        page_number=1,
        vector_distance=0.10,
        lexical_score=1.0,
        rrf_score=rrf_score,
    )


@pytest.mark.asyncio
async def test_baseline_reranker_returns_empty_for_no_evidence():

    reranker = BaselineReranker()

    results = await reranker.rerank(
        query="test query",
        evidence=[],
        top_k=5,
    )

    assert results == []


@pytest.mark.asyncio
async def test_baseline_reranker_returns_empty_for_zero_top_k():

    reranker = BaselineReranker()

    evidence = [
        make_evidence(0.5),
        make_evidence(0.4),
    ]

    results = await reranker.rerank(
        query="test query",
        evidence=evidence,
        top_k=0,
    )

    assert results == []


@pytest.mark.asyncio
async def test_baseline_reranker_returns_empty_for_negative_top_k():

    reranker = BaselineReranker()

    evidence = [
        make_evidence(0.5),
        make_evidence(0.4),
    ]

    results = await reranker.rerank(
        query="test query",
        evidence=evidence,
        top_k=-1,
    )

    assert results == []


@pytest.mark.asyncio
async def test_baseline_reranker_sorts_by_rrf_score():

    reranker = BaselineReranker()

    low = make_evidence(0.10, chunk_index=0)
    high = make_evidence(0.90, chunk_index=1)
    medium = make_evidence(0.50, chunk_index=2)

    evidence = [
        low,
        high,
        medium,
    ]

    results = await reranker.rerank(
        query="test query",
        evidence=evidence,
        top_k=5,
    )

    assert results == [
        high,
        medium,
        low,
    ]


@pytest.mark.asyncio
async def test_baseline_reranker_respects_top_k():

    reranker = BaselineReranker()

    evidence = [
        make_evidence(0.10, chunk_index=0),
        make_evidence(0.90, chunk_index=1),
        make_evidence(0.50, chunk_index=2),
        make_evidence(0.70, chunk_index=3),
        make_evidence(0.30, chunk_index=4),
    ]

    results = await reranker.rerank(
        query="test query",
        evidence=evidence,
        top_k=3,
    )

    assert len(results) == 3

    assert results[0].rrf_score == 0.90
    assert results[1].rrf_score == 0.70
    assert results[2].rrf_score == 0.50


@pytest.mark.asyncio
async def test_baseline_reranker_does_not_modify_original_list():

    first = make_evidence(0.10, chunk_index=0)
    second = make_evidence(0.90, chunk_index=1)
    third = make_evidence(0.50, chunk_index=2)

    evidence = [
        first,
        second,
        third,
    ]

    original_order = list(evidence)

    reranker = BaselineReranker()

    await reranker.rerank(
        query="test query",
        evidence=evidence,
        top_k=3,
    )

    assert evidence == original_order


@pytest.mark.asyncio
async def test_baseline_reranker_returns_all_when_top_k_exceeds_evidence():

    first = make_evidence(0.20, chunk_index=0)
    second = make_evidence(0.80, chunk_index=1)

    evidence = [
        first,
        second,
    ]

    reranker = BaselineReranker()

    results = await reranker.rerank(
        query="test query",
        evidence=evidence,
        top_k=100,
    )

    assert len(results) == 2

    assert results[0] is second
    assert results[1] is first


@pytest.mark.asyncio
async def test_baseline_reranker_preserves_evidence_objects():

    first = make_evidence(0.30, chunk_index=0)
    second = make_evidence(0.80, chunk_index=1)

    evidence = [
        first,
        second,
    ]

    reranker = BaselineReranker()

    results = await reranker.rerank(
        query="test query",
        evidence=evidence,
        top_k=2,
    )

    assert results[0] is second
    assert results[1] is first


@pytest.mark.asyncio
async def test_baseline_reranker_handles_equal_scores():

    first = make_evidence(0.50, chunk_index=0)
    second = make_evidence(0.50, chunk_index=1)

    evidence = [
        first,
        second,
    ]

    reranker = BaselineReranker()

    results = await reranker.rerank(
        query="test query",
        evidence=evidence,
        top_k=2,
    )

    assert len(results) == 2

    # sorted() is stable, so equal-score
    # evidence keeps its original order.
    assert results[0] is first
    assert results[1] is second
