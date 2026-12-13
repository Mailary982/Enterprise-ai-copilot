import json
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.rag.gemini_reranker import (
    GeminiReranker,
    RerankItem,
    RerankResponse,
    RerankResult,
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


def make_reranker() -> GeminiReranker:

    reranker = object.__new__(
        GeminiReranker
    )

    reranker.model = "test-model"

    return reranker


def make_response(
    rankings: list[dict],
) -> MagicMock:

    response = MagicMock()

    response.text = json.dumps(
        {
            "rankings": rankings,
        }
    )

    return response


def test_rerank_item_accepts_valid_score():

    item = RerankItem(
        evidence_id=1,
        score=0.85,
    )

    assert item.evidence_id == 1
    assert item.score == 0.85


def test_rerank_item_rejects_score_above_one():

    with pytest.raises(
        ValueError
    ):

        RerankItem(
            evidence_id=1,
            score=1.1,
        )


def test_rerank_item_rejects_negative_score():

    with pytest.raises(
        ValueError
    ):

        RerankItem(
            evidence_id=1,
            score=-0.1,
        )


def test_parse_response_returns_rankings():

    text = json.dumps(
        {
            "rankings": [
                {
                    "evidence_id": 1,
                    "score": 0.90,
                },
                {
                    "evidence_id": 2,
                    "score": 0.60,
                },
            ]
        }
    )

    results = GeminiReranker._parse_response(
        text
    )

    assert len(results) == 2

    assert (
        results[0].evidence_id
        == 1
    )

    assert (
        results[0].score
        == 0.90
    )

    assert (
        results[1].evidence_id
        == 2
    )

    assert (
        results[1].score
        == 0.60
    )


def test_parse_response_rejects_invalid_json():

    results = GeminiReranker._parse_response(
        "this is not json"
    )

    assert results == []


def test_parse_response_rejects_invalid_schema():

    text = json.dumps(
        {
            "rankings": [
                {
                    "evidence_id": 1,
                    "score": 2.0,
                }
            ]
        }
    )

    results = GeminiReranker._parse_response(
        text
    )

    assert results == []


def test_parse_response_rejects_duplicate_evidence_ids():

    text = json.dumps(
        {
            "rankings": [
                {
                    "evidence_id": 1,
                    "score": 0.90,
                },
                {
                    "evidence_id": 1,
                    "score": 0.50,
                },
            ]
        }
    )

    results = GeminiReranker._parse_response(
        text
    )

    assert results == []


def test_apply_rankings_sorts_by_gemini_score():

    first = make_evidence(
        rrf_score=0.90,
        chunk_index=0,
    )

    second = make_evidence(
        rrf_score=0.20,
        chunk_index=1,
    )

    third = make_evidence(
        rrf_score=0.50,
        chunk_index=2,
    )

    evidence = [
        first,
        second,
        third,
    ]

    rankings = [
        RerankResult(
            evidence_id=1,
            score=0.20,
        ),
        RerankResult(
            evidence_id=2,
            score=0.95,
        ),
        RerankResult(
            evidence_id=3,
            score=0.60,
        ),
    ]

    results = GeminiReranker._apply_rankings(
        evidence=evidence,
        rankings=rankings,
        top_k=3,
    )

    assert len(results) == 3

    assert (
        results[0].chunk_id
        == second.chunk_id
    )

    assert (
        results[1].chunk_id
        == third.chunk_id
    )

    assert (
        results[2].chunk_id
        == first.chunk_id
    )

    assert (
        results[0].rerank_score
        == 0.95
    )

    assert (
        results[1].rerank_score
        == 0.60
    )

    assert (
        results[2].rerank_score
        == 0.20
    )


def test_apply_rankings_respects_top_k():

    evidence = [
        make_evidence(0.10, 0),
        make_evidence(0.20, 1),
        make_evidence(0.30, 2),
    ]

    rankings = [
        RerankResult(
            evidence_id=1,
            score=0.90,
        ),
        RerankResult(
            evidence_id=2,
            score=0.80,
        ),
        RerankResult(
            evidence_id=3,
            score=0.70,
        ),
    ]

    results = GeminiReranker._apply_rankings(
        evidence=evidence,
        rankings=rankings,
        top_k=2,
    )

    assert len(results) == 2

    assert (
        results[0].rerank_score
        == 0.90
    )

    assert (
        results[1].rerank_score
        == 0.80
    )


def test_apply_rankings_rejects_missing_evidence_ids():

    evidence = [
        make_evidence(0.50, 0),
        make_evidence(0.40, 1),
        make_evidence(0.30, 2),
    ]

    rankings = [
        RerankResult(
            evidence_id=1,
            score=0.90,
        ),
        RerankResult(
            evidence_id=2,
            score=0.80,
        ),
    ]

    results = GeminiReranker._apply_rankings(
        evidence=evidence,
        rankings=rankings,
        top_k=3,
    )

    # Missing evidence ID causes fallback
    # to the original RRF ordering.
    assert len(results) == 3

    assert (
        results[0].rrf_score
        == 0.50
    )

    assert (
        results[1].rrf_score
        == 0.40
    )

    assert (
        results[2].rrf_score
        == 0.30
    )


def test_apply_rankings_rejects_invalid_evidence_id():

    evidence = [
        make_evidence(0.50, 0),
        make_evidence(0.40, 1),
    ]

    rankings = [
        RerankResult(
            evidence_id=1,
            score=0.90,
        ),
        RerankResult(
            evidence_id=99,
            score=0.80,
        ),
    ]

    results = GeminiReranker._apply_rankings(
        evidence=evidence,
        rankings=rankings,
        top_k=2,
    )

    assert len(results) == 2

    assert (
        results[0].rrf_score
        == 0.50
    )

    assert (
        results[1].rrf_score
        == 0.40
    )


def test_apply_rankings_preserves_original_evidence():

    evidence = [
        make_evidence(0.50, 0),
        make_evidence(0.40, 1),
    ]

    original_first = evidence[0]
    original_second = evidence[1]

    rankings = [
        RerankResult(
            evidence_id=1,
            score=0.30,
        ),
        RerankResult(
            evidence_id=2,
            score=0.90,
        ),
    ]

    results = GeminiReranker._apply_rankings(
        evidence=evidence,
        rankings=rankings,
        top_k=2,
    )

    assert (
        results[0].chunk_id
        == original_second.chunk_id
    )

    assert (
        results[1].chunk_id
        == original_first.chunk_id
    )

    # Original objects are not mutated.
    assert (
        original_first.rerank_score
        is None
    )

    assert (
        original_second.rerank_score
        is None
    )


def test_fallback_sorts_by_rrf_score():

    first = make_evidence(
        0.10,
        0,
    )

    second = make_evidence(
        0.90,
        1,
    )

    third = make_evidence(
        0.50,
        2,
    )

    results = GeminiReranker._fallback(
        evidence=[
            first,
            second,
            third,
        ],
        top_k=2,
    )

    assert len(results) == 2

    assert results[0] is second
    assert results[1] is third


@pytest.mark.asyncio
async def test_rerank_returns_empty_for_empty_evidence():

    reranker = make_reranker()

    results = await reranker.rerank(
        query="test query",
        evidence=[],
        top_k=5,
    )

    assert results == []


@pytest.mark.asyncio
async def test_rerank_returns_empty_for_zero_top_k():

    reranker = make_reranker()

    evidence = [
        make_evidence(0.5)
    ]

    results = await reranker.rerank(
        query="test query",
        evidence=evidence,
        top_k=0,
    )

    assert results == []


@pytest.mark.asyncio
async def test_rerank_returns_empty_for_negative_top_k():

    reranker = make_reranker()

    evidence = [
        make_evidence(0.5)
    ]

    results = await reranker.rerank(
        query="test query",
        evidence=evidence,
        top_k=-1,
    )

    assert results == []


@pytest.mark.asyncio
async def test_rerank_calls_gemini_and_applies_rankings():

    reranker = make_reranker()

    first = make_evidence(
        0.20,
        0,
    )

    second = make_evidence(
        0.80,
        1,
    )

    evidence = [
        first,
        second,
    ]

    response = make_response(
        [
            {
                "evidence_id": 1,
                "score": 0.95,
            },
            {
                "evidence_id": 2,
                "score": 0.40,
            },
        ]
    )

    reranker.client = MagicMock()

    reranker.client.aio.models.generate_content = (
        AsyncMock(
            return_value=response
        )
    )

    results = await reranker.rerank(
        query="Which policy applies?",
        evidence=evidence,
        top_k=2,
    )

    assert len(results) == 2

    assert (
        results[0].chunk_id
        == first.chunk_id
    )

    assert (
        results[0].rerank_score
        == 0.95
    )

    assert (
        results[1].chunk_id
        == second.chunk_id
    )

    assert (
        results[1].rerank_score
        == 0.40
    )

    reranker.client.aio.models.generate_content.assert_awaited_once()

    call = (
        reranker.client.aio.models.generate_content.await_args
    )

    assert (
        call.kwargs["model"]
        == "test-model"
    )

    assert (
        call.kwargs["config"].response_mime_type
        == "application/json"
    )


@pytest.mark.asyncio
async def test_rerank_falls_back_when_gemini_returns_empty_text():

    reranker = make_reranker()

    first = make_evidence(
        0.20,
        0,
    )

    second = make_evidence(
        0.80,
        1,
    )

    response = MagicMock()

    response.text = ""

    reranker.client = MagicMock()

    reranker.client.aio.models.generate_content = (
        AsyncMock(
            return_value=response
        )
    )

    results = await reranker.rerank(
        query="test query",
        evidence=[
            first,
            second,
        ],
        top_k=2,
    )

    assert len(results) == 2

    assert results[0] is second
    assert results[1] is first


@pytest.mark.asyncio
async def test_rerank_falls_back_when_gemini_returns_invalid_json():

    reranker = make_reranker()

    first = make_evidence(
        0.20,
        0,
    )

    second = make_evidence(
        0.80,
        1,
    )

    response = MagicMock()

    response.text = "invalid json"

    reranker.client = MagicMock()

    reranker.client.aio.models.generate_content = (
        AsyncMock(
            return_value=response
        )
    )

    results = await reranker.rerank(
        query="test query",
        evidence=[
            first,
            second,
        ],
        top_k=2,
    )

    assert len(results) == 2

    assert results[0] is second
    assert results[1] is first


@pytest.mark.asyncio
async def test_rerank_falls_back_when_gemini_omits_evidence():

    reranker = make_reranker()

    first = make_evidence(
        0.20,
        0,
    )

    second = make_evidence(
        0.80,
        1,
    )

    response = make_response(
        [
            {
                "evidence_id": 1,
                "score": 0.95,
            }
        ]
    )

    reranker.client = MagicMock()

    reranker.client.aio.models.generate_content = (
        AsyncMock(
            return_value=response
        )
    )

    results = await reranker.rerank(
        query="test query",
        evidence=[
            first,
            second,
        ],
        top_k=2,
    )

    assert len(results) == 2

    assert results[0] is second
    assert results[1] is first


@pytest.mark.asyncio
async def test_rerank_falls_back_when_gemini_returns_duplicate_ids():

    reranker = make_reranker()

    first = make_evidence(
        0.20,
        0,
    )

    second = make_evidence(
        0.80,
        1,
    )

    response = make_response(
        [
            {
                "evidence_id": 1,
                "score": 0.95,
            },
            {
                "evidence_id": 1,
                "score": 0.50,
            },
        ]
    )

    reranker.client = MagicMock()

    reranker.client.aio.models.generate_content = (
        AsyncMock(
            return_value=response
        )
    )

    results = await reranker.rerank(
        query="test query",
        evidence=[
            first,
            second,
        ],
        top_k=2,
    )

    assert len(results) == 2

    assert results[0] is second
    assert results[1] is first


@pytest.mark.asyncio
async def test_rerank_falls_back_when_gemini_raises_exception():

    reranker = make_reranker()

    first = make_evidence(
        0.20,
        0,
    )

    second = make_evidence(
        0.80,
        1,
    )

    reranker.client = MagicMock()

    reranker.client.aio.models.generate_content = (
        AsyncMock(
            side_effect=RuntimeError(
                "Gemini unavailable"
            )
        )
    )

    results = await reranker.rerank(
        query="test query",
        evidence=[
            first,
            second,
        ],
        top_k=2,
    )

    assert len(results) == 2

    assert results[0] is second
    assert results[1] is first