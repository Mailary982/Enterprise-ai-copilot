import uuid

import pytest

from app.evaluation.runner import (
    EvaluationObservation,
    EvaluationRunner,
)
from app.evaluation.schemas import EvaluationCase


def make_uuid(value: int) -> uuid.UUID:
    return uuid.UUID(
        f"00000000-0000-0000-0000-{value:012d}"
    )


@pytest.mark.asyncio
async def test_evaluate_case_passes_when_retrieval_and_citations_are_correct():

    expected_chunk = make_uuid(1)

    case = EvaluationCase(
        case_id="case_001",
        question="What is the policy?",
        expected_chunk_ids=frozenset(
            {expected_chunk}
        ),
        expected_citations=frozenset(
            {expected_chunk}
        ),
    )

    async def evaluator(
        evaluation_case: EvaluationCase,
    ) -> EvaluationObservation:

        assert (
            evaluation_case.case_id
            == "case_001"
        )

        return EvaluationObservation(
            retrieved_chunk_ids=[
                expected_chunk,
                make_uuid(2),
            ],
            cited_chunk_ids=[
                expected_chunk,
            ],
        )

    runner = EvaluationRunner(
        evaluator=evaluator,
        retrieval_k=5,
    )

    result = await runner.evaluate_case(case)

    assert result.case_id == "case_001"

    assert (
        result.retrieval.recall_at_k
        == 1.0
    )

    assert (
        result.retrieval.reciprocal_rank
        == 1.0
    )

    assert (
        result.citations.precision
        == 1.0
    )

    assert (
        result.citations.recall
        == 1.0
    )

    assert result.passed is True


@pytest.mark.asyncio
async def test_evaluate_case_fails_when_expected_chunk_is_not_retrieved():

    expected_chunk = make_uuid(1)

    case = EvaluationCase(
        case_id="case_002",
        question="What is the policy?",
        expected_chunk_ids=frozenset(
            {expected_chunk}
        ),
        expected_citations=frozenset(
            {expected_chunk}
        ),
    )

    async def evaluator(
        evaluation_case: EvaluationCase,
    ) -> EvaluationObservation:

        return EvaluationObservation(
            retrieved_chunk_ids=[
                make_uuid(2),
                make_uuid(3),
            ],
            cited_chunk_ids=[],
        )

    runner = EvaluationRunner(
        evaluator=evaluator,
    )

    result = await runner.evaluate_case(case)

    assert (
        result.retrieval.recall_at_k
        == 0.0
    )

    assert (
        result.retrieval.reciprocal_rank
        == 0.0
    )

    assert (
        result.citations.recall
        == 0.0
    )

    assert result.passed is False


@pytest.mark.asyncio
async def test_evaluate_case_respects_retrieval_k():

    first_expected = make_uuid(1)
    second_expected = make_uuid(2)

    case = EvaluationCase(
        case_id="case_003",
        question="Question",
        expected_chunk_ids=frozenset(
            {
                first_expected,
                second_expected,
            }
        ),
        expected_citations=frozenset(
            {
                first_expected,
            }
        ),
    )

    async def evaluator(
        evaluation_case: EvaluationCase,
    ) -> EvaluationObservation:

        return EvaluationObservation(
            retrieved_chunk_ids=[
                first_expected,
                make_uuid(3),
                second_expected,
            ],
            cited_chunk_ids=[
                first_expected,
            ],
        )

    runner = EvaluationRunner(
        evaluator=evaluator,
        retrieval_k=2,
        minimum_recall=0.5,
        minimum_citation_recall=1.0,
    )

    result = await runner.evaluate_case(case)

    assert (
        result.retrieval.recall_at_k
        == 0.5
    )

    assert result.passed is True


@pytest.mark.asyncio
async def test_evaluate_multiple_cases():

    chunk_one = make_uuid(1)
    chunk_two = make_uuid(2)

    cases = [
        EvaluationCase(
            case_id="case_001",
            question="Question one",
            expected_chunk_ids=frozenset(
                {chunk_one}
            ),
            expected_citations=frozenset(
                {chunk_one}
            ),
        ),
        EvaluationCase(
            case_id="case_002",
            question="Question two",
            expected_chunk_ids=frozenset(
                {chunk_two}
            ),
            expected_citations=frozenset(
                {chunk_two}
            ),
        ),
    ]

    async def evaluator(
        case: EvaluationCase,
    ) -> EvaluationObservation:

        if case.case_id == "case_001":
            chunk = chunk_one
        else:
            chunk = chunk_two

        return EvaluationObservation(
            retrieved_chunk_ids=[chunk],
            cited_chunk_ids=[chunk],
        )

    runner = EvaluationRunner(
        evaluator=evaluator,
    )

    results = await runner.evaluate(cases)

    assert len(results) == 2

    assert results[0].case_id == "case_001"
    assert results[1].case_id == "case_002"

    assert all(
        result.passed
        for result in results
    )


@pytest.mark.asyncio
async def test_summary_calculates_aggregate_metrics():

    chunk_one = make_uuid(1)
    chunk_two = make_uuid(2)

    cases = [
        EvaluationCase(
            case_id="case_001",
            question="Question one",
            expected_chunk_ids=frozenset(
                {chunk_one}
            ),
            expected_citations=frozenset(
                {chunk_one}
            ),
        ),
        EvaluationCase(
            case_id="case_002",
            question="Question two",
            expected_chunk_ids=frozenset(
                {chunk_two}
            ),
            expected_citations=frozenset(
                {chunk_two}
            ),
        ),
    ]

    async def evaluator(
        case: EvaluationCase,
    ) -> EvaluationObservation:

        if case.case_id == "case_001":
            return EvaluationObservation(
                retrieved_chunk_ids=[
                    chunk_one
                ],
                cited_chunk_ids=[
                    chunk_one
                ],
            )

        return EvaluationObservation(
            retrieved_chunk_ids=[
                make_uuid(99)
            ],
            cited_chunk_ids=[],
        )

    runner = EvaluationRunner(
        evaluator=evaluator,
    )

    results = await runner.evaluate(cases)

    summary = runner.summarize(results)

    assert summary.total_cases == 2
    assert summary.passed_cases == 1
    assert summary.failed_cases == 1

    assert (
        summary.average_recall_at_k
        == 0.5
    )

    assert (
        summary.mean_reciprocal_rank
        == 0.5
    )

    assert (
        summary.average_citation_precision
        == 0.5
    )

    assert (
        summary.average_citation_recall
        == 0.5
    )

    assert summary.pass_rate == 0.5


def test_runner_rejects_invalid_k():

    async def evaluator(
        case: EvaluationCase,
    ) -> EvaluationObservation:

        return EvaluationObservation(
            retrieved_chunk_ids=[],
            cited_chunk_ids=[],
        )

    with pytest.raises(
        ValueError,
        match="retrieval_k",
    ):
        EvaluationRunner(
            evaluator=evaluator,
            retrieval_k=0,
        )


def test_runner_rejects_invalid_recall_threshold():

    async def evaluator(
        case: EvaluationCase,
    ) -> EvaluationObservation:

        return EvaluationObservation(
            retrieved_chunk_ids=[],
            cited_chunk_ids=[],
        )

    with pytest.raises(
        ValueError,
        match="minimum_recall",
    ):
        EvaluationRunner(
            evaluator=evaluator,
            minimum_recall=1.5,
        )


def test_runner_rejects_invalid_citation_threshold():

    async def evaluator(
        case: EvaluationCase,
    ) -> EvaluationObservation:

        return EvaluationObservation(
            retrieved_chunk_ids=[],
            cited_chunk_ids=[],
        )

    with pytest.raises(
        ValueError,
        match="minimum_citation_recall",
    ):
        EvaluationRunner(
            evaluator=evaluator,
            minimum_citation_recall=-0.1,
        )


def test_empty_summary():

    async def evaluator(
        case: EvaluationCase,
    ) -> EvaluationObservation:

        return EvaluationObservation(
            retrieved_chunk_ids=[],
            cited_chunk_ids=[],
        )

    runner = EvaluationRunner(
        evaluator=evaluator,
    )

    summary = runner.summarize([])

    assert summary.total_cases == 0
    assert summary.passed_cases == 0
    assert summary.failed_cases == 0
    assert summary.average_recall_at_k == 0.0
    assert summary.mean_reciprocal_rank == 0.0
    assert (
        summary.average_citation_precision
        == 0.0
    )
    assert (
        summary.average_citation_recall
        == 0.0
    )
    assert summary.pass_rate == 0.0