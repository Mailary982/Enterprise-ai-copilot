# ADR-001: PostgreSQL + pgvector and Hybrid Retrieval

## Context
The platform requires both transactional multi-tenant application tables (users, documents, conversations, approvals, audit logs) and vector similarity search.

## Decision
Use PostgreSQL 16 with `pgvector` for vector similarity search alongside PostgreSQL full-text search (`tsvector`/`tsquery`), fused via deterministic Reciprocal Rank Fusion (RRF) and reranked with Gemini.

## Tradeoffs
- **Pros**: Single transactional store, ACID guarantees between document status and chunk embeddings, zero cross-service synchronization drift, native `tenant_id` SQL filtering.
- **Cons**: Scales vertically before requiring read replicas or dedicated vector sharding; optimal for portfolio and mid-market enterprise workloads.
