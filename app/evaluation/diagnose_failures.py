from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from uuid import UUID

from app.db.session import AsyncSessionLocal
from app.evaluation.dataset import EvaluationDatasetLoader
from app.evaluation.rag_adapter import RAGRetrievalEvaluationAdapter
from app.rag.service import RAGService


TENANT_ID = UUID("00000000-0000-0000-0000-000000000001")

FAILED_CASE_IDS = {
    "company_faq_01",
    "activepieces_trigger_memory_01",
    "activepieces_prefilled_values_01",
    "activepieces_approval_01",
}


async def main() -> None:
    logging.basicConfig(
        level=logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    project_root = Path(__file__).resolve().parents[2]
    dataset_path = (
        project_root
        / "tests"
        / "evaluation"
        / "datasets"
        / "rag_eval.json"
    )

    dataset = EvaluationDatasetLoader.load(dataset_path)

    cases = [
        case
        for case in dataset
        if case.case_id in FAILED_CASE_IDS
    ]

    if not cases:
        raise RuntimeError("No failed evaluation cases were found.")

    async with AsyncSessionLocal() as session:
        rag_service = RAGService(session=session)

        adapter = RAGRetrievalEvaluationAdapter(
            rag_service=rag_service,
            tenant_id=TENANT_ID,
        )

        print("=" * 80)
        print("RAG FAILURE DIAGNOSTIC")
        print("=" * 80)
        print(f"Tenant: {TENANT_ID}")
        print(f"Cases: {len(cases)}")
        print()

        for case in cases:
            print("=" * 80)
            print(f"CASE: {case.case_id}")
            print("-" * 80)
            print(f"Question: {case.question}")
            print()

            print("Expected chunk IDs:")
            if case.expected_chunk_ids:
                for chunk_id in case.expected_chunk_ids:
                    print(f"  {chunk_id}")
            else:
                print("  NONE")
            print()

            try:
                evidence, _ = await rag_service._retrieve(
                    question=case.question,
                    tenant_id=TENANT_ID,
                )
                observation = await adapter(case)
                retrieved_ids = set(observation.retrieved_chunk_ids)

                print(f"Retrieved evidence: {len(evidence)}")
                print()

                if not evidence:
                    print("RESULT: NO EVIDENCE RETURNED")
                    print()
                    continue

                expected = set(case.expected_chunk_ids)

                for index, item in enumerate(evidence, start=1):
                    marker = " <-- EXPECTED" if item.chunk_id in expected else ""

                    print(f"[{index}] {item.document_name}")
                    print(f"    chunk_id: {item.chunk_id}")
                    print(f"    page: {item.page_number}")
                    print(f"    chunk_index: {item.chunk_index}")
                    print(f"    vector_distance: {item.vector_distance}")
                    print(f"    lexical_score: {item.lexical_score}")
                    print(f"    rrf_score: {item.rrf_score}")
                    print(f"    rerank_score: {item.rerank_score}")
                    print(f"    {marker}")

                    content = " ".join(item.content.split())

                    if len(content) > 350:
                        content = content[:350] + "..."

                    print(f"    content: {content}")
                    print()

                print("DIAGNOSIS")
                print("-" * 80)

                if expected & retrieved_ids:
                    print("EXPECTED CHUNK FOUND IN FINAL EVIDENCE.")
                    print(
                        "The evaluation dataset or evaluator may be the problem."
                    )
                else:
                    print("EXPECTED CHUNK NOT FOUND IN FINAL EVIDENCE.")
                    print("This is a genuine retrieval/ranking miss.")

                print()

            except Exception as exc:
                print("ERROR DURING DIAGNOSTIC")
                print(f"{type(exc).__name__}: {exc}")
                print()

        print("=" * 80)
        print("DIAGNOSTIC COMPLETE")
        print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())