from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_permission
from app.auth.rbac import Permission
from app.auth.schemas import AuthenticatedUser
from app.db.session import get_db
from app.models.workflow import AuditEvent
from app.observability.metrics import get_metrics_registry
from app.services.cache import get_cache_service

router = APIRouter(tags=["observability"])


class AuditEventResponse(BaseModel):
    id: uuid.UUID
    actor_id: uuid.UUID | None
    event_type: str
    target: str
    outcome: str
    request_id: str | None
    details: dict[str, object]
    timestamp: datetime


@router.get("/metrics")
async def get_metrics(
    current_user: AuthenticatedUser = Depends(require_permission(Permission.METRICS_READ)),
) -> dict[str, Any]:
    """Return operational metrics (latency percentiles, errors, tool calls, tokens, cost, cache)."""
    cache_stats = get_cache_service().stats()
    return get_metrics_registry().snapshot(cache_stats=cache_stats)


@router.get("/metrics/prometheus", response_class=PlainTextResponse)
async def get_prometheus_metrics(
    current_user: AuthenticatedUser = Depends(require_permission(Permission.METRICS_READ)),
) -> str:
    """Expose Prometheus-compatible text metrics."""
    return get_metrics_registry().to_prometheus()


@router.get("/audit-events", response_model=list[AuditEventResponse])
async def list_audit_events(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: AuthenticatedUser = Depends(require_permission(Permission.AUDIT_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[AuditEventResponse]:
    """List tenant-scoped audit events (admin/audit permission required)."""
    result = await db.execute(
        select(AuditEvent)
        .where(AuditEvent.tenant_id == current_user.tenant_id)
        .order_by(AuditEvent.timestamp.desc())
        .offset(offset)
        .limit(limit)
    )
    rows = list(result.scalars().all())
    return [
        AuditEventResponse(
            id=row.id,
            actor_id=row.actor_id,
            event_type=row.event_type,
            target=row.target,
            outcome=row.outcome,
            request_id=row.request_id,
            details=row.details,
            timestamp=row.timestamp,
        )
        for row in rows
    ]
