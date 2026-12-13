# API Reference

All protected endpoints require `Authorization: Bearer <jwt>` and enforce server-side `tenant_id` scoping from the database user record.

## Authentication & Session
- `POST /auth/login` — Exchange email & password for JWT `access_token`.
- `POST /auth/session` — Establish session returning `access_token`, `user_id`, `tenant_id`, `email`, `role`, `is_admin`.
- `GET /auth/me` — Return authenticated user's identity, tenant, and role.

## Documents (`documents:read`, `documents:write`, `documents:delete`)
- `POST /documents` — Upload PDF/TXT document (max size enforced, SHA-256 tenant deduplication, async ingestion).
- `GET /documents?offset=0&limit=20` — Paginated tenant document list.
- `GET /documents/{document_id}` — Document status and metadata.
- `DELETE /documents/{document_id}` — Delete document, chunks, and object storage file.
- `POST /documents/{document_id}/retry` — Retry failed document ingestion.

## Copilot Chat & Conversations (`chat:query`)
- `POST /chat` — Execute LangGraph copilot workflow (accepts `?question=` query param or JSON `{ "question": "...", "conversation_id": "..." }`). Returns `answer`, `citations`, `route`, `conversation_id`, `message_id`, `tool_calls`, `approval_request_id`, `report_id`, `token_usage`.
- `POST /chat/stream` — Server-Sent Events (`text/event-stream`) emitting `route`, `tool`, `token`, `citations`, `approval`, `metadata`, `done`.
- `GET /conversations` — List user's tenant-scoped conversations.
- `GET /conversations/{conversation_id}` — Retrieve full conversation message history.

## Reports, Feedback & Human Approvals
- `POST /feedback` (`feedback:write`) — Rate assistant message (`rating` -1..5, optional `reason`).
- `POST /reports` (`tool:report_generate`) — Trigger async report generation (`202 Accepted`), returns task ID.
- `GET /reports` (`documents:read`) — List generated reports.
- `GET /tasks/{task_id}` (`documents:read`) — Poll async report task status & artifact URI.
- `GET /approvals` (`documents:read`) — List approval requests for the tenant.
- `POST /approvals/{approval_id}/approve` (`approval:review`) — Admin approves and executes pending high-risk action.
- `POST /approvals/{approval_id}/reject` (`approval:review`) — Admin rejects pending high-risk action.

## Health & Observability
- `GET /health/live` — Liveness probe (no external dependencies).
- `GET /health/ready` — Readiness probe (verifies PostgreSQL connectivity).
- `GET /metrics` (`metrics:read`) — JSON snapshot of request counts, `p50`/`p95` latencies, tool failures, tokens/cost, and cache stats.
- `GET /metrics/prometheus` (`metrics:read`) — Prometheus text exposition.
- `GET /audit-events` (`audit:read`) — Paginated tenant-scoped security & business audit log.
