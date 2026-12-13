from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_permission
from app.auth.rbac import Permission
from app.auth.schemas import AuthenticatedUser
from app.db.session import get_db
from app.models.workflow import Feedback, Message
from app.tools.audit import record_audit_event

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackRequest(BaseModel):
    message_id: uuid.UUID
    rating: int = Field(ge=-1, le=5)
    reason: str | None = Field(default=None, max_length=2000)


class FeedbackResponse(BaseModel):
    id: uuid.UUID
    message_id: uuid.UUID
    rating: int
    reason: str | None
    created_at: datetime


@router.post("", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
async def submit_feedback(
    payload: FeedbackRequest,
    current_user: AuthenticatedUser = Depends(require_permission(Permission.FEEDBACK_WRITE)),
    db: AsyncSession = Depends(get_db),
) -> FeedbackResponse:
    message = await db.scalar(
        select(Message).where(
            Message.id == payload.message_id,
            Message.tenant_id == current_user.tenant_id,
        )
    )
    if message is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Message not found.",
        )

    entry = Feedback(
        id=uuid.uuid4(),
        tenant_id=current_user.tenant_id,
        message_id=message.id,
        user_id=current_user.user_id,
        rating=payload.rating,
        reason=payload.reason.strip() if payload.reason else None,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)

    await record_audit_event(
        db,
        tenant_id=current_user.tenant_id,
        actor_id=current_user.user_id,
        event_type="feedback.submitted",
        target=f"message:{message.id}",
        outcome="success",
        details={"rating": payload.rating},
    )

    return FeedbackResponse(
        id=entry.id,
        message_id=entry.message_id,
        rating=entry.rating,
        reason=entry.reason,
        created_at=entry.created_at,
    )
