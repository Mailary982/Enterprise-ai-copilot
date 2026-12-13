from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.evaluation.metrics import (
    calculate_citation_metrics,
    calculate_retrieval_metrics,
)
from app.evaluation.schemas import (
    EvaluationCase,
    EvaluationResult,
)


class EvaluationExecutor(Protocol):
    """
    Executes one evaluation case and returns observations.
    """

    async def __call__(
        self,
        case: EvaluationCase,
    ) -> "EvaluationObservation":
        ...


@dataclass(frozen=True)
class EvaluationObservation:
    """
    Raw observations collected from the RAG system.
    """

    retrieved_chunk_ids: list
    cited_chunk_ids: list


@dataclass(frozen=True)
class EvaluationSummary:
    """
    Aggregate evaluation metrics across all cases.
    """

    total_cases: int
    passed_cases: int
    failed_cases: int

    average_recall_at_k: float
    average_reciprocal_rank: float

    average_citation_precision: float
    average_citation_recall: float

    @property
    def mean_reciprocal_rank(self) -> float:
        """
        Compatibility alias.
        """

        return self.average_reciprocal_rank

    @property
    def pass_rate(self) -> float:
        """
        Percentage of cases that passed.
        """

        if self.total_cases == 0:
            return 0.0

        return self.passed_cases / self.total_cases


class EvaluationRunner:
    """
    Runs deterministic RAG evaluations.

    Supports both:
      - full retrieval + citation evaluation
      - retrieval-only evaluation
    """

    def __init__(
        self,
        evaluator: EvaluationExecutor | None = None,
        retrieval_k: int = 5,
        minimum_recall: float = 1.0,
        minimum_citation_precision: float = 1.0,
        minimum_citation_recall: float = 1.0,
        *,
        executor: EvaluationExecutor | None = None,
        min_recall_at_k: float | None = None,
        min_citation_precision: float | None = None,
        min_citation_recall: float | None = None,
        retrieval_only: bool = False,
    ) -> None:

        if evaluator is not None and executor is not None:
            raise ValueError(
                "Provide either evaluator or executor, not both."
            )

        resolved_evaluator = (
            evaluator
            if evaluator is not None
            else executor
        )

        if resolved_evaluator is None:
            raise ValueError(
                "An evaluator or executor must be provided."
            )

        if retrieval_k < 1:
            raise ValueError(
                "retrieval_k must be >= 1."
            )

        if min_recall_at_k is not None:
            minimum_recall = min_recall_at_k

        if min_citation_precision is not None:
            minimum_citation_precision = (
                min_citation_precision
            )

        if min_citation_recall is not None:
            minimum_citation_recall = (
                min_citation_recall
            )

        self.evaluator = resolved_evaluator
        self.executor = resolved_evaluator

        self.retrieval_k = retrieval_k

        self.minimum_recall = (
            self._validate_threshold(
                minimum_recall,
                "minimum_recall",
            )
        )

        self.minimum_citation_precision = (
            self._validate_threshold(
                minimum_citation_precision,
                "minimum_citation_precision",
            )
        )

        self.minimum_citation_recall = (
            self._validate_threshold(
                minimum_citation_recall,
                "minimum_citation_recall",
            )
        )

        self.min_recall_at_k = self.minimum_recall

        self.min_citation_precision = (
            self.minimum_citation_precision
        )

        self.min_citation_recall = (
            self.minimum_citation_recall
        )

        self.retrieval_only = retrieval_only

    @staticmethod
    def _validate_threshold(
        value: float,
        name: str,
    ) -> float:

        if not 0.0 <= value <= 1.0:
            raise ValueError(
                f"{name} must be between 0 and 1."
            )

        return float(value)

    async def evaluate_case(
        self,
        case: EvaluationCase,
    ) -> EvaluationResult:

        observation = await self.evaluator(case)

        retrieval_metrics = (
            calculate_retrieval_metrics(
                retrieved_chunk_ids=(
                    observation.retrieved_chunk_ids
                ),
                expected_chunk_ids=(
                    case.expected_chunk_ids
                ),
                k=self.retrieval_k,
            )
        )

        citation_metrics = (
            calculate_citation_metrics(
                cited_chunk_ids=(
                    observation.cited_chunk_ids
                ),
                expected_chunk_ids=(
                    case.expected_citations
                ),
            )
        )

        if self.retrieval_only:
            passed = (
                retrieval_metrics.recall_at_k
                >= self.minimum_recall
            )

        else:
            passed = (
                retrieval_metrics.recall_at_k
                >= self.minimum_recall
                and citation_metrics.precision
                >= self.minimum_citation_precision
                and citation_metrics.recall
                >= self.minimum_citation_recall
            )

        return EvaluationResult(
            case_id=case.case_id,
            retrieval=retrieval_metrics,
            citations=citation_metrics,
            passed=passed,
        )

    async def evaluate(
        self,
        cases: list[EvaluationCase],
    ) -> list[EvaluationResult]:

        results: list[EvaluationResult] = []

        for case in cases:
            result = await self.evaluate_case(case)
            results.append(result)

        return results

    def summary(
        self,
        results: list[EvaluationResult],
    ) -> EvaluationSummary:

        total_cases = len(results)

        if total_cases == 0:
            return EvaluationSummary(
                total_cases=0,
                passed_cases=0,
                failed_cases=0,
                average_recall_at_k=0.0,
                average_reciprocal_rank=0.0,
                average_citation_precision=0.0,
                average_citation_recall=0.0,
            )

        passed_cases = sum(
            1
            for result in results
            if result.passed
        )

        failed_cases = (
            total_cases - passed_cases
        )

        return EvaluationSummary(
            total_cases=total_cases,
            passed_cases=passed_cases,
            failed_cases=failed_cases,
            average_recall_at_k=(
                sum(
                    result.retrieval.recall_at_k
                    for result in results
                )
                / total_cases
            ),
            average_reciprocal_rank=(
                sum(
                    result.retrieval.reciprocal_rank
                    for result in results
                )
                / total_cases
            ),
            average_citation_precision=(
                sum(
                    result.citations.precision
                    for result in results
                )
                / total_cases
            ),
            average_citation_recall=(
                sum(
                    result.citations.recall
                    for result in results
                )
                / total_cases
            ),
        )

    def summarize(
        self,
        results: list[EvaluationResult],
    ) -> EvaluationSummary:
        """
        Compatibility alias for summary().
        """

        return self.summary(results)