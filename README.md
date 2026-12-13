# Enterprise AI Knowledge & Operations Copilot

A production-oriented, multi-tenant enterprise AI backend and web interface demonstrating hybrid RAG, stateful LangGraph agent orchestration, RBAC & tenant isolation, controlled SQL analytics, human-in-the-loop approvals, automated evaluation, observability, containerization, and AWS IaC.

## Key Capabilities

- **Multi-Tenant Security & RBAC**: JWT authentication (`/auth/login`, `/auth/session`, `/auth/me`), Argon2 password hashing, server-side tenant isolation, and role-based access control (`viewer`, `member`, `analyst`, `operator`, `admin`).
- **Document Ingestion Pipeline**: PDF & TXT parsing, normalization, deterministic chunking, SHA-256 deduplication, local or S3-compatible object storage, Gemini embeddings, and async lifecycle (`uploaded -> processing -> indexed | failed`).
- **Hybrid RAG & Grounding**: Query decomposition, `pgvector` semantic search, PostgreSQL FTS lexical search, Reciprocal Rank Fusion (RRF), Gemini semantic reranking, citation extraction, and insufficient-evidence refusal.
- **Controlled LangGraph Agent (`app/agents/`)**:
  - Routes across `rag`, `sql`, `mixed`, `report`, `calculator`, `notification`, and `refuse`.
  - Prompt-injection guardrails & untrusted document sanitization.
  - Permission-gated tools (`document_search`, `sql_analytics`, `calculator`, `report_generator`, `notification_send`).
  - Read-only SQL analytics validated with `sqlparse` and wrapped in tenant-scoped CTEs.
  - Human approval gate (`POST /approvals/{id}/approve`, `POST /approvals/{id}/reject`) for high-risk external actions.
- **Observability & Audit**: Correlation `X-Request-ID` / trace context, structured JSON logs with PII/secret redaction, latency percentiles (`p50`/`p95`), token/cost tracking, `GET /metrics`, `GET /metrics/prometheus`, and `GET /audit-events`.

## Quickstart (Local Development)

1. **Configure environment**:
   ```bash
   cp .env.example .env
   # Set GEMINI_API_KEY and JWT_SECRET_KEY (min 32 chars)
   ```
2. **Start PostgreSQL (`pgvector`) & Redis via Docker**:
   ```bash
   docker compose up -d postgres redis
   ```
3. **Install backend & apply migrations**:
   ```bash
   pip install -e ".[dev]"
   alembic upgrade head
   python scripts/seed_dev.py
   uvicorn app.main:app --reload --port 8000
   ```
4. **Start frontend**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

## Full Stack with Docker Compose

```bash
docker compose up --build
```
- API & OpenAPI docs: `http://localhost:8000/docs`
- Web UI: `http://localhost:5173`

## Testing & Evaluation

```bash
# Unit, security, and evaluation suites
pytest tests/unit tests/security tests/evaluation -q

# Integration tests (requires PostgreSQL/pgvector running)
pytest tests/integration -q

# Offline multi-workflow evaluation regression gate
python scripts/run_full_eval.py
```

## Documentation

- [Architecture](docs/architecture.md)
- [API Reference](docs/api.md)
- [Threat Model & Security Controls](docs/threat-model.md)
- [Evaluation Methodology & Results](docs/evaluation.md)
- [AWS Infrastructure](infra/aws/README.md)
- [Architecture Decisions](docs/decisions/ADR-001-pgvector-and-hybrid-retrieval.md)
