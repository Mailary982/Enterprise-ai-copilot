from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path

from app.db.session import AsyncSessionLocal
from app.evaluation.dataset import EvaluationDatasetLoader
from app.evaluation.rag_adapter import (
    RAGRetrievalEvaluationAdapter,
)
from app.evaluation.runner import EvaluationRunner
from app.evaluation.schemas import EvaluationResult
from app.rag.service import RAGService


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run retrieval-only RAG evaluation."
        )
    )

    parser.add_argument(
        "--tenant-id",
        required=True,
        help="Tenant UUID containing indexed evaluation documents.",
    )

    parser.add_argument(
        "--dataset",
        default="tests/evaluation/datasets/rag_eval.json",
        help="Evaluation dataset JSON path.",
    )

    parser.add_argument(
        "--retrieval-k",
        type=int,
        default=5,
        help="K used for Recall@K.",
    )

    parser.add_argument(
        "--min-recall",
        type=float,
        default=1.0,
        help="Minimum Recall@K required for a case to pass.",
    )

    parser.add_argument(
        "--output",
        default=(
            "tests/evaluation/datasets/"
            "rag_retrieval_eval_results.json"
        ),
        help="Output JSON path.",
    )

    return parser


def result_to_dict(
    result: EvaluationResult,
) -> dict[str, object]:

    return {
        "case_id": result.case_id,
        "retrieval": {
            "recall_at_k": (
                result.retrieval.recall_at_k
            ),
            "reciprocal_rank": (
                result.retrieval.reciprocal_rank
            ),
        },
        "passed": result.passed,
    }


async def run_evaluation(
    tenant_id: uuid.UUID,
    dataset_path: Path,
    output_path: Path,
    retrieval_k: int,
    min_recall: float,
) -> int:

    cases = EvaluationDatasetLoader.load(
        dataset_path
    )

    async with AsyncSessionLocal() as session:

        rag_service = RAGService(
            session=session
        )

        adapter = RAGRetrievalEvaluationAdapter(
            rag_service=rag_service,
            tenant_id=tenant_id,
        )

        runner = EvaluationRunner(
            executor=adapter,
            retrieval_k=retrieval_k,
            min_recall_at_k=min_recall,
            retrieval_only=True,
        )

        results = await runner.evaluate(cases)

        summary = runner.summarize(results)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        json.dumps(
            [
                result_to_dict(result)
                for result in results
            ],
            indent=2,
        ),
        encoding="utf-8",
    )

    print()
    print("=" * 64)
    print("RAG RETRIEVAL EVALUATION")
    print("=" * 64)

    print(
        f"Cases:                 "
        f"{summary.total_cases}"
    )

    print(
        f"Passed:                "
        f"{summary.passed_cases}/"
        f"{summary.total_cases}"
    )

    print(
        f"Failed:                "
        f"{summary.failed_cases}/"
        f"{summary.total_cases}"
    )

    print(
        f"Pass rate:             "
        f"{summary.pass_rate:.2%}"
    )

    print(
        f"Average Recall@{retrieval_k}:      "
        f"{summary.average_recall_at_k:.4f}"
    )

    print(
        f"Mean Reciprocal Rank:   "
        f"{summary.mean_reciprocal_rank:.4f}"
    )

    print(
        f"Detailed results:      "
        f"{output_path}"
    )

    print("=" * 64)

    print()
    print("CASE RESULTS")
    print("-" * 64)

    for result in results:

        status = (
            "PASS"
            if result.passed
            else "FAIL"
        )

        print(
            f"{status:<5} "
            f"{result.case_id:<34} "
            f"Recall@{retrieval_k}="
            f"{result.retrieval.recall_at_k:.2f} "
            f"RR="
            f"{result.retrieval.reciprocal_rank:.2f}"
        )

    return (
        0
        if summary.failed_cases == 0
        else 1
    )


def main() -> None:

    parser = build_parser()
    args = parser.parse_args()

    tenant_id = uuid.UUID(
        args.tenant_id
    )

    exit_code = asyncio.run(
        run_evaluation(
            tenant_id=tenant_id,
            dataset_path=Path(
                args.dataset
            ),
            output_path=Path(
                args.output
            ),
            retrieval_k=args.retrieval_k,
            min_recall=args.min_recall,
        )
    )

    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()