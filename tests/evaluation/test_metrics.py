import uuid

from app.evaluation.metrics import (
    calculate_citation_metrics,
    calculate_retrieval_metrics,
    citation_precision,
    citation_recall,
    recall_at_k,
    reciprocal_rank,
)


def make_id(value: int) -> uuid.UUID:
    return uuid.UUID(
        f"00000000-0000-0000-0000-{value:012d}"
    )


def test_recall_at_k():

    first = make_id(1)
    second = make_id(2)
    third = make_id(3)

    assert (
        recall_at_k(
            retrieved_chunk_ids=[
                first,
                second,
                third,
            ],
            expected_chunk_ids=frozenset(
                {
                    first,
                    second,
                }
            ),
            k=2,
        )
        == 1.0
    )


def test_recall_at_k_partial_match():

    first = make_id(1)
    second = make_id(2)
    third = make_id(3)

    assert (
        recall_at_k(
            retrieved_chunk_ids=[
                first,
                third,
            ],
            expected_chunk_ids=frozenset(
                {
                    first,
                    second,
                }
            ),
            k=2,
        )
        == 0.5
    )


def test_recall_at_k_does_not_use_results_after_k():

    first = make_id(1)
    second = make_id(2)

    assert (
        recall_at_k(
            retrieved_chunk_ids=[
                second,
                first,
            ],
            expected_chunk_ids=frozenset(
                {
                    first,
                }
            ),
            k=1,
        )
        == 0.0
    )


def test_reciprocal_rank_first_result():

    first = make_id(1)
    second = make_id(2)

    assert (
        reciprocal_rank(
            retrieved_chunk_ids=[
                first,
                second,
            ],
            expected_chunk_ids=frozenset(
                {first}
            ),
        )
        == 1.0
    )


def test_reciprocal_rank_second_result():

    first = make_id(1)
    second = make_id(2)

    assert (
        reciprocal_rank(
            retrieved_chunk_ids=[
                first,
                second,
            ],
            expected_chunk_ids=frozenset(
                {second}
            ),
        )
        == 0.5
    )


def test_reciprocal_rank_returns_zero_when_not_found():

    first = make_id(1)
    second = make_id(2)

    assert (
        reciprocal_rank(
            retrieved_chunk_ids=[
                first,
            ],
            expected_chunk_ids=frozenset(
                {second}
            ),
        )
        == 0.0
    )


def test_citation_precision():

    first = make_id(1)
    second = make_id(2)
    third = make_id(3)

    assert (
        citation_precision(
            cited_chunk_ids=[
                first,
                second,
            ],
            expected_chunk_ids=frozenset(
                {
                    first,
                    third,
                }
            ),
        )
        == 0.5
    )


def test_citation_recall():

    first = make_id(1)
    second = make_id(2)

    assert (
        citation_recall(
            cited_chunk_ids=[
                first,
            ],
            expected_chunk_ids=frozenset(
                {
                    first,
                    second,
                }
            ),
        )
        == 0.5
    )


def test_complete_retrieval_metrics():

    first = make_id(1)
    second = make_id(2)

    metrics = calculate_retrieval_metrics(
        retrieved_chunk_ids=[
            first,
            second,
        ],
        expected_chunk_ids=frozenset(
            {second}
        ),
        k=2,
    )

    assert metrics.recall_at_k == 1.0

    assert metrics.reciprocal_rank == 0.5


def test_complete_citation_metrics():

    first = make_id(1)
    second = make_id(2)

    metrics = calculate_citation_metrics(
        cited_chunk_ids=[
            first,
        ],
        expected_chunk_ids=frozenset(
            {
                first,
                second,
            }
        ),
    )

    assert metrics.precision == 1.0

    assert metrics.recall == 0.5