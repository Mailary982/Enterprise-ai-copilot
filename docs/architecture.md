# System Architecture

## Logical Request Flow

```mermaid
flowchart LR
    UI["React Web UI"] --> API["FastAPI + Middleware (RequestID, SizeLimit, SecurityHeaders, RateLimit)"]
    API --> Auth["JWT Auth & RBAC"]
    Auth --> Graph["LangGraph CopilotOrchestrator"]
    Graph --> Guard["Prompt-Injection Guardrails"]
    Guard --> Router["Intent Router"]
    Router --> RAG["Hybrid RAG (pgvector + FTS + RRF + Rerank)"]
    Router --> SQL["Read-Only SQL Analytics (sqlparse + Tenant CTE)"]
    Router --> Calc["Deterministic AST Calculator"]
    Router --> Report["Report Generator -> Object Storage"]
    Router --> Approval["Human Approval Gate"]
    RAG --> Ground["Grounding & Citation Validator"]
    SQL --> Ground
    Ground --> Audit["Audit Events + Observability Metrics"]
```

## Component Responsibilities

| Component | Module | Responsibility |
| --- | --- | --- |
| API & Middleware | `app/api/` | Validation, rate limiting, `X-Request-ID`, error normalization, security headers |
| Auth & RBAC | `app/auth/` | JWT verification, Argon2 hashing, tenant enforcement, role permission matrix |
| LangGraph Orchestrator | `app/agents/` | Explicit `AgentState`, injection defense, intent routing, bounded execution |
| Tools | `app/tools/` | `document_search`, `sql_analytics`, `calculator`, `report_generator`, `notification_send` |
| Ingestion | `app/ingestion/` | PDF/TXT parsing, text normalization, deterministic chunking, Local/S3 storage |
| Retrieval & RAG | `app/retrieval/`, `app/rag/` | Query decomposition, pgvector + FTS hybrid RRF, Gemini reranking, grounding |
| Cache & State | `app/services/cache.py` | Redis-backed cache with in-memory LRU fallback |
| Observability | `app/observability/` | Secret/PII log redaction, latency percentiles, token/cost tracking, `/metrics` |
| Evaluation | `app/evaluation/` | `Recall@K`, `Precision@K`, `MRR`, `NDCG@K`, faithfulness, relevance, offline suite |
