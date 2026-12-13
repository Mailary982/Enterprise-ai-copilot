from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.auth.rbac import Permission, has_permission
from app.auth.schemas import AuthenticatedUser
from app.db.session import get_db
from app.main import app
from app.tools.base import ToolPermissionError
from app.tools.notification import NotificationTool
from app.tools.report_generator import ReportGeneratorTool
from app.tools.sql_analytics import SQLAnalyticsTool

client = TestClient(app)

USER_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
TENANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


async def _override_db():
    yield None


def test_rbac_permission_matrix() -> None:
    assert has_permission("viewer", Permission.TOOL_DOCUMENT_SEARCH)
    assert not has_permission("viewer", Permission.TOOL_SQL_ANALYTICS)
    assert not has_permission("viewer", Permission.DOCUMENTS_WRITE)
    assert has_permission("analyst", Permission.TOOL_SQL_ANALYTICS)
    assert has_permission("analyst", Permission.TOOL_REPORT_GENERATE)
    assert not has_permission("analyst", Permission.TOOL_NOTIFICATION_SEND)
    assert has_permission("operator", Permission.TOOL_NOTIFICATION_SEND)
    assert not has_permission("operator", Permission.APPROVAL_REVIEW)
    assert has_permission("admin", Permission.APPROVAL_REVIEW)
    assert has_permission("admin", Permission.AUDIT_READ)


@pytest.mark.asyncio
async def test_tool_authorization_blocks_unprivileged_roles() -> None:
    viewer = AuthenticatedUser(
        user_id=USER_ID, tenant_id=TENANT_ID, email="v@e.com", role="viewer"
    )
    analyst = AuthenticatedUser(
        user_id=USER_ID, tenant_id=TENANT_ID, email="a@e.com", role="analyst"
    )

    with pytest.raises(ToolPermissionError):
        await SQLAnalyticsTool().execute(viewer, "SELECT COUNT(*) FROM refund_cases")

    with pytest.raises(ToolPermissionError):
        await ReportGeneratorTool().execute(viewer, title="Risk", topic="Risks")

    with pytest.raises(ToolPermissionError):
        await NotificationTool().request_approval(
            analyst,
            recipient="finance@example.com",
            subject="Report",
            body="Approved",
        )


def test_metrics_and_audit_endpoints_require_admin() -> None:
    previous = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        user_id=USER_ID, tenant_id=TENANT_ID, email="a@e.com", role="analyst"
    )
    try:
        assert client.get("/metrics").status_code == 403
        assert client.get("/audit-events").status_code == 403
        assert client.post(f"/approvals/{uuid.uuid4()}/approve").status_code == 403

        app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
            user_id=USER_ID, tenant_id=TENANT_ID, email="admin@e.com", is_admin=True
        )
        metrics_res = client.get("/metrics")
        assert metrics_res.status_code == 200
        assert "requests" in metrics_res.json()
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
