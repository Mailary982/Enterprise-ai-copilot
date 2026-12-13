# ADR-003: Server-Side Tenant Isolation & CTE-Scoped Read-Only SQL

## Context
AI assistants accessing business data risk cross-tenant leaks and destructive SQL if client-supplied tenant IDs or raw LLM-generated SQL are trusted.

## Decision
1. Derive `tenant_id` exclusively from the authenticated database user record.
2. Validate all analytical SQL with `sqlparse` (single `SELECT` only, allowlisted tables, no comments/DML/DDL, row limit, `statement_timeout`) and wrap queries in tenant-filtered CTEs (`WHERE tenant_id = CAST(:tenant_id AS uuid)`).

## Tradeoffs
- **Pros**: Even a valid `SELECT` query cannot inspect another tenant's rows or system tables.
- **Cons**: Queries are limited to the explicitly allowlisted analytics schema (`refund_cases`, `support_incidents`, `project_risks`).
