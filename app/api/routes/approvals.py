from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_permission
from app.auth.rbac import Permission
from app.auth.schemas import AuthenticatedUser
from app.db.session import get_db
from app.models.workflow import ApprovalRequest
from app.tools.audit import record_audit_event
from app.tools.notification import NotificationTool

router = APIRouter(prefix="/approvals", tags=["approvals"])


class ApprovalDecisionRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=1000)


class ApprovalResponse(BaseModel):
    id: uuid.UUID
    action_type: str
    tool_name: str
    summary: str
    payload: dict[str, object]
    status: str
    requested_by: uuid.UUID
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    review_comment: str | None
    execution_result: dict[str, object] | None
    created_at: datetime


def _serialize(item: ApprovalRequest) -> ApprovalResponse:
    return ApprovalResponse(
        id=item.id,
        action_type=item.action_type,
        tool_name=item.tool_name,
        summary=item.summary,
        payload=item.payload,
        status=item.status,
        requested_by=item.requested_by,
        reviewed_by=item.reviewed_by,
        reviewed_at=item.reviewed_at,
        review_comment=item.review_comment,
        execution_result=item.execution_result,
        created_at=item.created_at,
    )


@router.get("", response_model=list[ApprovalResponse])
async def list_approvals(
    status_filter: str | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: AuthenticatedUser = Depends(require_permission(Permission.DOCUMENTS_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[ApprovalResponse]:
    stmt = select(ApprovalRequest).where(ApprovalRequest.tenant_id == current_user.tenant_id)
    if status_filter:
        stmt = stmt.where(ApprovalRequest.status == status_filter)
    stmt = stmt.order_by(ApprovalRequest.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(stmt)
    return [_serialize(row) for row in result.scalars().all()]


@router.post("/{approval_id}/approve", response_model=ApprovalResponse)
async def approve_request(
    approval_id: uuid.UUID,
    decision: ApprovalDecisionRequest | None = None,
    current_user: AuthenticatedUser = Depends(require_permission(Permission.APPROVAL_REVIEW)),
    db: AsyncSession = Depends(get_db),
) -> ApprovalResponse:
    item = await db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.id == approval_id,
            ApprovalRequest.tenant_id == current_user.tenant_id,
        )
    )
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found.",
        )

    if item.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Approval request is already '{item.status}'.",
        )

    execution_result = await NotificationTool.execute_approved(item.payload)
    item.status = "executed"
    item.reviewed_by = current_user.user_id
    item.reviewed_at = datetime.now(UTC)
    item.review_comment = decision.comment if decision else None
    item.execution_result = execution_result
    await db.commit()
    await db.refresh(item)

    await record_audit_event(
        db,
        tenant_id=current_user.tenant_id,
        actor_id=current_user.user_id,
        event_type="approval.approved_and_executed",
        target=f"approval:{item.id}",
        outcome="success",
        details={"tool_name": item.tool_name, "execution_result": execution_result},
    )
    return _serialize(item)


@router.post("/{approval_id}/reject", response_model=ApprovalResponse)
async def reject_request(
    approval_id: uuid.UUID,
    decision: ApprovalDecisionRequest | None = None,
    current_user: AuthenticatedUser = Depends(require_permission(Permission.APPROVAL_REVIEW)),
    db: AsyncSession = Depends(get_db),
) -> ApprovalResponse:
    item = await db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.id == approval_id,
            ApprovalRequest.tenant_id == current_user.tenant_id,
        )
    )
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found.",
        )

    if item.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Approval request is already '{item.status}'.",
        )

    item.status = "rejected"
    item.reviewed_by = current_user.user_id
    item.reviewed_at = datetime.now(UTC)
    item.review_comment = decision.comment if decision else None
    await db.commit()
    await db.refresh(item)

    await record_audit_event(
        db,
        tenant_id=current_user.tenant_id,
        actor_id=current_user.user_id,
        event_type="approval.rejected",
        target=f"approval:{item.id}",
        outcome="denied",
        details={"tool_name": item.tool_name, "comment": item.review_comment},
    )
    return _serialize(item)
