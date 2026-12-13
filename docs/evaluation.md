# Evaluation Methodology & Regression Results

## Retrieval Evaluation (`app/evaluation/`)

- **Metrics**: `Recall@K`, `Precision@K`, `MRR` (Mean Reciprocal Rank), `NDCG@K`, `Citation Precision`, `Citation Recall`.
- **Dataset**: `tests/evaluation/datasets/rag_eval.json` (20 annotated retrieval cases).
- **Recorded baseline run** (`tests/evaluation/datasets/rag_retrieval_eval_results.json`):
  - **16 / 20 cases passed** (`80%` Recall@5 pass rate in recorded run; 4 diagnostic failure IDs tracked in `app/evaluation/diagnose_failures.py`).

## Full Copilot Workflow & Generation Evaluation (`copilot_eval_v2`)

- **Metrics**: Route accuracy, expected keyword coverage, lexical faithfulness (`calculate_generation_metrics`), answer relevance, and citation correctness.
- **Dataset**: `tests/evaluation/datasets/copilot_eval_v2.json` (10 cases spanning direct factual, multi-hop, unanswerable, conflicting versions, structured SQL, mixed RAG+SQL, report generation, approval-gated action, adversarial prompt injection, and cross-tenant authorization).
- **Measured Offline Regression Run** (`scripts/run_full_eval.py` -> `tests/evaluation/datasets/copilot_eval_v2_results.json`):
  - **Total cases**: `10`
  - **Passed**: `10 / 10` (`100%` pass rate)
  - Direct factual faithfulness: `0.975`, multi-hop faithfulness: `0.9474`, conflicting versions faithfulness: `0.9565`.

## Running Evaluations

```bash
# Unit & metric tests
pytest tests/evaluation -q

# Full offline workflow regression gate
python scripts/run_full_eval.py

# Live Postgres + Gemini retrieval benchmark (requires DB & seeded corpus)
python -m app.evaluation.run_rag_eval --tenant-id 00000000-0000-0000-0000-000000000001
```
