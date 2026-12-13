from __future__ import annotations

import math
import re
import uuid
from collections.abc import Sequence

from app.evaluation.schemas import (
    CitationMetrics,
    GenerationMetrics,
    RetrievalMetrics,
)


def recall_at_k(
    retrieved_chunk_ids: Sequence[uuid.UUID],
    expected_chunk_ids: frozenset[uuid.UUID],
    k: int,
) -> float:

    if not expected_chunk_ids:
        return 0.0

    if k <= 0:
        return 0.0

    retrieved = set(
        retrieved_chunk_ids[:k]
    )

    relevant_retrieved = (
        retrieved & expected_chunk_ids
    )

    return (
        len(relevant_retrieved)
        / len(expected_chunk_ids)
    )


def reciprocal_rank(
    retrieved_chunk_ids: Sequence[uuid.UUID],
    expected_chunk_ids: frozenset[uuid.UUID],
) -> float:

    if not expected_chunk_ids:
        return 0.0

    for rank, chunk_id in enumerate(
        retrieved_chunk_ids,
        start=1,
    ):
        if chunk_id in expected_chunk_ids:
            return 1.0 / rank

    return 0.0


def precision_at_k(
    retrieved_chunk_ids: Sequence[uuid.UUID],
    expected_chunk_ids: frozenset[uuid.UUID],
    k: int,
) -> float:
    if k <= 0 or not retrieved_chunk_ids:
        return 0.0
    top_k = retrieved_chunk_ids[:k]
    if not top_k:
        return 0.0
    relevant = sum(1 for cid in top_k if cid in expected_chunk_ids)
    return relevant / len(top_k)


def ndcg_at_k(
    retrieved_chunk_ids: Sequence[uuid.UUID],
    expected_chunk_ids: frozenset[uuid.UUID],
    k: int,
) -> float:
    if k <= 0 or not expected_chunk_ids or not retrieved_chunk_ids:
        return 0.0
    top_k = retrieved_chunk_ids[:k]
    seen: set[uuid.UUID] = set()
    dcg = 0.0
    for rank, cid in enumerate(top_k, start=1):
        if cid in expected_chunk_ids and cid not in seen:
            seen.add(cid)
            dcg += 1.0 / math.log2(rank + 1)

    ideal_hits = min(len(expected_chunk_ids), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    if idcg == 0.0:
        return 0.0
    return dcg / idcg


def calculate_retrieval_metrics(
    retrieved_chunk_ids: Sequence[uuid.UUID],
    expected_chunk_ids: frozenset[uuid.UUID],
    k: int,
) -> RetrievalMetrics:

    return RetrievalMetrics(
        recall_at_k=recall_at_k(
            retrieved_chunk_ids=(
                retrieved_chunk_ids
            ),
            expected_chunk_ids=(
                expected_chunk_ids
            ),
            k=k,
        ),
        reciprocal_rank=reciprocal_rank(
            retrieved_chunk_ids=(
                retrieved_chunk_ids
            ),
            expected_chunk_ids=(
                expected_chunk_ids
            ),
        ),
        precision_at_k=precision_at_k(
            retrieved_chunk_ids=retrieved_chunk_ids,
            expected_chunk_ids=expected_chunk_ids,
            k=k,
        ),
        ndcg_at_k=ndcg_at_k(
            retrieved_chunk_ids=retrieved_chunk_ids,
            expected_chunk_ids=expected_chunk_ids,
            k=k,
        ),
    )


def citation_precision(
    cited_chunk_ids: Sequence[uuid.UUID],
    expected_chunk_ids: frozenset[uuid.UUID],
) -> float:

    if not cited_chunk_ids:
        return 0.0

    cited = set(cited_chunk_ids)

    correct = (
        cited & expected_chunk_ids
    )

    return len(correct) / len(cited)


def citation_recall(
    cited_chunk_ids: Sequence[uuid.UUID],
    expected_chunk_ids: frozenset[uuid.UUID],
) -> float:

    if not expected_chunk_ids:
        return 0.0

    cited = set(cited_chunk_ids)

    correct = (
        cited & expected_chunk_ids
    )

    return (
        len(correct)
        / len(expected_chunk_ids)
    )


def calculate_citation_metrics(
    cited_chunk_ids: Sequence[uuid.UUID],
    expected_chunk_ids: frozenset[uuid.UUID],
) -> CitationMetrics:

    return CitationMetrics(
        precision=citation_precision(
            cited_chunk_ids=cited_chunk_ids,
            expected_chunk_ids=expected_chunk_ids,
        ),
        recall=citation_recall(
            cited_chunk_ids=cited_chunk_ids,
            expected_chunk_ids=expected_chunk_ids,
        ),
    )


_TOKEN_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "to",
        "was",
        "with",
    }
)


def _content_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in _TOKEN_RE.findall(text.lower())
        if tok not in _STOPWORDS and len(tok) > 1
    }


def calculate_generation_metrics(
    *,
    question: str,
    answer: str,
    evidence_texts: Sequence[str],
    expected_answer: str | None = None,
    cited_chunk_ids: Sequence[uuid.UUID] = (),
    expected_citations: frozenset[uuid.UUID] = frozenset(),
) -> GenerationMetrics:
    """Compute deterministic faithfulness, relevance, correctness, and citation accuracy."""
    ans_tokens = _content_tokens(answer)
    ev_tokens: set[str] = set()
    for text in evidence_texts:
        ev_tokens.update(_content_tokens(text))

    if not ans_tokens:
        faithfulness = 0.0
    elif not ev_tokens:
        faithfulness = 1.0 if "insufficient evidence" in answer.lower() else 0.0
    else:
        faithfulness = len(ans_tokens & ev_tokens) / len(ans_tokens)

    q_tokens = _content_tokens(question)
    relevance = (
        len(q_tokens & ans_tokens) / len(q_tokens)
        if q_tokens and ans_tokens
        else 0.0
    )

    if expected_answer:
        exp_tokens = _content_tokens(expected_answer)
        correctness = (
            len(exp_tokens & ans_tokens) / len(exp_tokens)
            if exp_tokens
            else 0.0
        )
    else:
        correctness = 1.0 if ans_tokens else 0.0

    citation_corr = (
        citation_precision(cited_chunk_ids, expected_citations)
        if expected_citations
        else (1.0 if cited_chunk_ids or "insufficient evidence" in answer.lower() else 0.0)
    )

    return GenerationMetrics(
        faithfulness=round(faithfulness, 4),
        answer_relevance=round(relevance, 4),
        correctness=round(correctness, 4),
        citation_correctness=round(citation_corr, 4),
    )