from __future__ import annotations

import re
import time
import uuid
from typing import Any

import sqlparse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.rbac import Permission
from app.auth.schemas import AuthenticatedUser
from app.config.settings import get_settings
from app.tools.base import (
    BaseTool,
    ToolResult,
    ToolValidationError,
    compute_input_hash,
)

ALLOWED_SQL_SCHEMA: dict[str, tuple[str, ...]] = {
    "refund_cases": (
        "id",
        "customer_name",
        "customer_tier",
        "amount_usd",
        "reason",
        "policy_applied",
        "exception_granted",
        "status",
        "occurred_at",
    ),
    "support_incidents": (
        "id",
        "ticket_key",
        "priority",
        "response_minutes",
        "sla_target_minutes",
        "sla_met",
        "summary",
        "occurred_at",
    ),
    "project_risks": (
        "id",
        "project_name",
        "owner",
        "severity",
        "likelihood",
        "mitigation_status",
        "description",
        "updated_at",
    ),
}

_FORBIDDEN_KEYWORDS = frozenset(
    {
        "INSERT",
        "UPDATE",
        "DELETE",
        "DROP",
        "ALTER",
        "CREATE",
        "TRUNCATE",
        "GRANT",
        "REVOKE",
        "COPY",
        "EXECUTE",
        "CALL",
        "MERGE",
        "VACUUM",
        "SET",
        "DO",
        "INTO",
        "ATTACH",
        "DETACH",
        "PRAGMA",
        "REPLACE",
    }
)

_FORBIDDEN_IDENTIFIERS = frozenset(
    {
        "pg_catalog",
        "information_schema",
        "pg_sleep",
        "pg_user",
        "pg_shadow",
        "pg_roles",
        "pg_stat_activity",
        "users",
        "tenants",
        "documents",
        "document_chunks",
        "audit_events",
    }
)

_TABLE_REF_RE = re.compile(r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_\.]*)", re.IGNORECASE)
_LIMIT_RE = re.compile(r"\bLIMIT\s+(\d+)\b", re.IGNORECASE)


class SQLAnalyticsTool(BaseTool):
    """
    Constrained, read-only SQL analytics tool with strict AST/keyword validation,
    schema allowlisting, row/timeout caps, and mandatory server-side tenant isolation.
    """

    name = "sql_analytics"
    description = (
        "Run read-only analytical SELECT queries over approved business tables "
        "(refund_cases, support_incidents, project_risks)."
    )
    risk_level = "medium"
    required_permission = Permission.TOOL_SQL_ANALYTICS
    requires_approval = False

    def __init__(self, session: AsyncSession | None = None) -> None:
        self.session = session

    @classmethod
    def validate_sql(cls, raw_sql: str, max_rows: int = 100) -> str:
        """Validate that raw_sql is a single read-only SELECT against allowlisted tables."""
        sql = raw_sql.strip()
        if not sql:
            raise ToolValidationError("SQL query must not be empty.")

        if "--" in sql or "/*" in sql or "*/" in sql:
            raise ToolValidationError("SQL comments are not permitted.")

        # Strip a single trailing semicolon before parsing.
        if sql.endswith(";"):
            sql = sql[:-1].strip()

        if ";" in sql:
            raise ToolValidationError("Multiple SQL statements are not permitted.")

        parsed = sqlparse.parse(sql)
        if len(parsed) != 1:
            raise ToolValidationError("Exactly one SQL statement is permitted.")

        stmt = parsed[0]
        if stmt.get_type() != "SELECT":  # type: ignore[no-untyped-call]
            raise ToolValidationError("Only SELECT queries are permitted.")

        lowered = sql.lower()
        for forbidden_ident in _FORBIDDEN_IDENTIFIERS:
            if re.search(rf"\b{re.escape(forbidden_ident)}\b", lowered):
                raise ToolValidationError(
                    f"Access to restricted table or function '{forbidden_ident}' is forbidden."
                )

        for token in stmt.flatten():  # type: ignore[no-untyped-call]
            upper_val = token.value.upper()
            if token.ttype in sqlparse.tokens.Keyword and upper_val in _FORBIDDEN_KEYWORDS:
                raise ToolValidationError(f"SQL keyword '{upper_val}' is forbidden.")
            if token.ttype in sqlparse.tokens.Keyword.DML and upper_val != "SELECT":
                raise ToolValidationError(f"SQL DML '{upper_val}' is forbidden.")
            if token.ttype in sqlparse.tokens.Keyword.DDL:
                raise ToolValidationError(f"SQL DDL '{upper_val}' is forbidden.")

        table_matches = _TABLE_REF_RE.findall(sql)
        if not table_matches:
            raise ToolValidationError("Query must select from an allowlisted table.")

        for table_ref in table_matches:
            normalized_table = table_ref.split(".")[-1].strip().lower()
            if normalized_table not in ALLOWED_SQL_SCHEMA:
                raise ToolValidationError(
                    f"Table '{table_ref}' is not in the approved analytics schema."
                )

        limit_match = _LIMIT_RE.search(sql)
        if limit_match:
            requested_limit = int(limit_match.group(1))
            if requested_limit > max_rows:
                sql = _LIMIT_RE.sub(f"LIMIT {max_rows}", sql, count=1)
        else:
            sql = f"{sql} LIMIT {max_rows}"

        return sql

    @classmethod
    def build_tenant_scoped_sql(cls, validated_sql: str) -> str:
        """
        Wrap the validated query in tenant-scoped CTEs so every table alias
        exposes ONLY rows belonging to :tenant_id and excludes tenant_id itself.
        """
        cte_parts: list[str] = []
        for table_name, columns in ALLOWED_SQL_SCHEMA.items():
            cols_sql = ", ".join(columns)
            cte_parts.append(
                f"{table_name} AS ("
                f"SELECT {cols_sql} FROM {table_name} "
                f"WHERE tenant_id = CAST(:tenant_id AS uuid)"
                f")"
            )
        cte_prefix = "WITH " + ", ".join(cte_parts)
        return f"{cte_prefix} {validated_sql}"

    @staticmethod
    def infer_sql_from_question(question: str) -> str:
        """Deterministic SQL template selector for structured analytics questions."""
        q = question.lower()
        if "refund" in q:
            if "exception" in q:
                return (
                    "SELECT customer_tier, COUNT(*) AS refund_count, "
                    "COALESCE(SUM(amount_usd), 0) AS total_amount_usd "
                    "FROM refund_cases WHERE exception_granted = true "
                    "GROUP BY customer_tier"
                )
            if "how many" in q or "count" in q or "total" in q:
                return (
                    "SELECT customer_tier, status, COUNT(*) AS refund_count, "
                    "COALESCE(SUM(amount_usd), 0) AS total_amount_usd "
                    "FROM refund_cases GROUP BY customer_tier, status "
                    "ORDER BY refund_count DESC"
                )
            return (
                "SELECT customer_name, customer_tier, amount_usd, reason, "
                "policy_applied, exception_granted, status, occurred_at "
                "FROM refund_cases ORDER BY occurred_at DESC LIMIT 20"
            )

        if "incident" in q or "sla" in q or "support" in q or "p1" in q:
            return (
                "SELECT priority, COUNT(*) AS incident_count, "
                "AVG(response_minutes) AS avg_response_minutes, "
                "SUM(CASE WHEN sla_met THEN 1 ELSE 0 END) AS sla_met_count "
                "FROM support_incidents GROUP BY priority ORDER BY priority ASC"
            )

        if "risk" in q or "project" in q:
            return (
                "SELECT project_name, owner, severity, likelihood, "
                "mitigation_status, description "
                "FROM project_risks ORDER BY severity ASC, project_name ASC LIMIT 25"
            )

        return (
            "SELECT customer_tier, COUNT(*) AS refund_count, "
            "COALESCE(SUM(amount_usd), 0) AS total_amount_usd "
            "FROM refund_cases GROUP BY customer_tier"
        )

    async def execute(
        self,
        user: AuthenticatedUser,
        sql: str,
    ) -> ToolResult:
        start = time.perf_counter()
        settings = get_settings()
        input_hash = compute_input_hash({"sql": sql, "tenant_id": str(user.tenant_id)})
        self.authorize(user)

        try:
            validated_sql = self.validate_sql(sql, max_rows=settings.sql_max_rows)
        except ToolValidationError as exc:
            return ToolResult(
                tool_name=self.name,
                status="failed",
                summary="SQL validation rejected query.",
                error=str(exc),
                latency_ms=round((time.perf_counter() - start) * 1000.0, 2),
                input_hash=input_hash,
            )

        if self.session is None or not hasattr(self.session, "execute"):
            return ToolResult(
                tool_name=self.name,
                status="failed",
                summary="Database session unavailable.",
                error="No active SQL database session.",
                latency_ms=round((time.perf_counter() - start) * 1000.0, 2),
                input_hash=input_hash,
            )

        scoped_sql = self.build_tenant_scoped_sql(validated_sql)
        timeout_ms = int(settings.sql_query_timeout_seconds * 1000)

        try:
            await self.session.execute(text(f"SET LOCAL statement_timeout = '{timeout_ms}ms'"))
            result = await self.session.execute(
                text(scoped_sql),
                {"tenant_id": str(user.tenant_id)},
            )
            columns = list(result.keys())
            raw_rows = result.fetchall()
            rows: list[dict[str, Any]] = [
                {
                    col: (str(val) if isinstance(val, uuid.UUID) else val)
                    for col, val in zip(columns, row, strict=False)
                }
                for row in raw_rows
            ]
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            return ToolResult(
                tool_name=self.name,
                status="success",
                summary=f"Executed read-only SQL query; returned {len(rows)} row(s).",
                data={
                    "sql": validated_sql,
                    "columns": columns,
                    "rows": rows,
                    "row_count": len(rows),
                },
                latency_ms=latency_ms,
                input_hash=input_hash,
            )
        except Exception as exc:
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            return ToolResult(
                tool_name=self.name,
                status="failed",
                summary="SQL analytics execution failed.",
                error=str(exc),
                latency_ms=latency_ms,
                input_hash=input_hash,
            )
