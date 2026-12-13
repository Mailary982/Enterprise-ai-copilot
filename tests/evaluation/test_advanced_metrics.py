from __future__ import annotations

import uuid
from pathlib import Path

import pytest

from app.evaluation.metrics import (
    calculate_generation_metrics,
    ndcg_at_k,
    precision_at_k,
)
from scripts.run_full_eval import run_offline_suite

C1 = uuid.UUID("00000000-0000-0000-0000-000000000001")
C2 = uuid.UUID("00000000-0000-0000-0000-000000000002")
C3 = uuid.UUID("00000000-0000-0000-0000-000000000003")


def test_precision_and_ndcg_at_k() -> None:
    expected = frozenset({C1, C2})
    retrieved = [C3, C1, C2]
    assert precision_at_k(retrieved, expected, k=3) == pytest.approx(2 / 3)
    assert 0.5 < ndcg_at_k(retrieved, expected, k=3) < 1.0
    assert ndcg_at_k([C1, C2], expected, k=2) == pytest.approx(1.0)


def test_generation_metrics() -> None:
    metrics = calculate_generation_metrics(
        question="What is the enterprise refund policy?",
        answer="Enterprise customers may request a refund within 30 calendar days.",
        evidence_texts=[
            "Enterprise customers may normally request a refund within 30 calendar days."
        ],
        expected_answer="30 calendar days",
        cited_chunk_ids=[C1],
        expected_citations=frozenset({C1}),
    )
    assert metrics.faithfulness >= 0.7
    assert metrics.correctness == 1.0
    assert metrics.citation_correctness == 1.0


@pytest.mark.asyncio
async def test_offline_copilot_v2_evaluation_suite() -> None:
    dataset_path = Path("tests/evaluation/datasets/copilot_eval_v2.json")
    summary = await run_offline_suite(dataset_path)
    assert summary["total_cases"] == 10
    assert summary["passed_cases"] == 10
    assert summary["pass_rate"] == 1.0
