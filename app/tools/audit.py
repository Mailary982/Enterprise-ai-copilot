from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workflow import AuditEvent, ToolExecution

audit_logger = logging.getLogger("enterprise_ai_copilot.audit")


async def record_audit_event(
    session: AsyncSession | None,
    *,
    tenant_id: object,
    actor_id: object | None,
    event_type: str,
    target: str,
    outcome: str,
    request_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Write a structured audit log entry and persist an AuditEvent when DB is real."""
    audit_logger.info(
        "audit_event event_type=%s target=%s outcome=%s",
        event_type,
        target,
        outcome,
        extra={
            "event": "audit_event",
            "tenant_id": str(tenant_id),
            "actor_id": str(actor_id) if actor_id else None,
            "event_type": event_type,
            "target": target,
            "outcome": outcome,
            "request_id": request_id,
            "details": details or {},
        },
    )

    if session is None or not hasattr(session, "add") or not hasattr(session, "commit"):
        return

    try:
        event = AuditEvent(
            tenant_id=tenant_id,
            actor_id=actor_id,
            event_type=event_type,
            target=target,
            outcome=outcome,
            request_id=request_id,
            details=details or {},
        )
        session.add(event)
        await session.commit()
    except Exception:
        if hasattr(session, "rollback"):
            await session.rollback()


async def record_tool_execution(
    session: AsyncSession | None,
    *,
    tenant_id: object,
    conversation_id: object | None,
    user_id: object,
    tool_name: str,
    input_hash: str,
    status: str,
    latency_ms: float,
    error_message: str | None = None,
) -> None:
    """Persist a ToolExecution record when a real database session is present."""
    if session is None or not hasattr(session, "add") or not hasattr(session, "commit"):
        return

    try:
        execution = ToolExecution(
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            user_id=user_id,
            tool_name=tool_name,
            input_hash=input_hash,
            status=status,
            latency_ms=latency_ms,
            error_message=error_message,
        )
        session.add(execution)
        await session.commit()
    except Exception:
        if hasattr(session, "rollback"):
            await session.rollback()
