from __future__ import annotations

import uuid
from dataclasses import dataclass, field


@dataclass(frozen=True)
class EvaluationCase:
    """
    One deterministic RAG evaluation case.

    expected_chunk_ids:
        Chunk IDs that are considered relevant evidence
        for the question.

    expected_answer:
        Optional reference answer used by answer-quality
        evaluators.

    expected_citations:
        Optional chunk IDs that the final answer is expected
        to cite.
    """

    case_id: str
    question: str
    expected_chunk_ids: frozenset[uuid.UUID] = field(
        default_factory=frozenset
    )
    expected_answer: str | None = None
    expected_citations: frozenset[uuid.UUID] = field(
        default_factory=frozenset
    )


@dataclass(frozen=True)
class RetrievalMetrics:
    """
    Deterministic retrieval-quality metrics.
    """

    recall_at_k: float
    reciprocal_rank: float
    precision_at_k: float = 0.0
    ndcg_at_k: float = 0.0


@dataclass(frozen=True)
class GenerationMetrics:
    """Deterministic generation-quality metrics."""

    faithfulness: float
    answer_relevance: float
    correctness: float
    citation_correctness: float


@dataclass(frozen=True)
class CitationMetrics:
    """
    Deterministic citation-quality metrics.
    """

    precision: float
    recall: float


@dataclass(frozen=True)
class EvaluationResult:
    """
    Complete result for one evaluation case.
    """

    case_id: str
    retrieval: RetrievalMetrics
    citations: CitationMetrics
    passed: bool