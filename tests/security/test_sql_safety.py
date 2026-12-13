from __future__ import annotations

import pytest

from app.tools.base import ToolValidationError
from app.tools.sql_analytics import SQLAnalyticsTool


@pytest.mark.parametrize(
    "unsafe_sql",
    [
        "DROP TABLE refund_cases",
        "DELETE FROM refund_cases",
        "UPDATE refund_cases SET status = 'approved'",
        "INSERT INTO refund_cases VALUES ('x')",
        "SELECT * FROM users",
        "SELECT * FROM document_chunks",
        "SELECT * FROM pg_catalog.pg_tables",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM refund_cases; DROP TABLE users;",
        "SELECT * FROM refund_cases -- comment",
        "SELECT * FROM refund_cases /* block */",
        "SELECT pg_sleep(10) FROM refund_cases",
    ],
)
def test_unsafe_sql_queries_are_rejected(unsafe_sql: str) -> None:
    with pytest.raises(ToolValidationError):
        SQLAnalyticsTool.validate_sql(unsafe_sql)


def test_valid_sql_is_capped_and_tenant_scoped() -> None:
    validated = SQLAnalyticsTool.validate_sql(
        "SELECT customer_tier, COUNT(*) FROM refund_cases GROUP BY customer_tier",
        max_rows=50,
    )
    assert validated.endswith("LIMIT 50")

    scoped = SQLAnalyticsTool.build_tenant_scoped_sql(validated)
    assert "WHERE tenant_id = CAST(:tenant_id AS uuid)" in scoped
    assert "WITH refund_cases AS" in scoped
