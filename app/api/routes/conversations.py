from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_permission
from app.auth.rbac import Permission
from app.auth.schemas import AuthenticatedUser
from app.db.session import get_db
from app.models.workflow import Conversation, Message

router = APIRouter(prefix="/conversations", tags=["conversations"])


class MessageResponse(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    route: str | None
    citations: list[dict[str, object]]
    tool_calls: list[dict[str, object]]
    token_usage: dict[str, object]
    created_at: datetime


class ConversationSummaryResponse(BaseModel):
    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(ConversationSummaryResponse):
    messages: list[MessageResponse]


@router.get("", response_model=list[ConversationSummaryResponse])
async def list_conversations(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: AuthenticatedUser = Depends(require_permission(Permission.CHAT_QUERY)),
    db: AsyncSession = Depends(get_db),
) -> list[ConversationSummaryResponse]:
    result = await db.execute(
        select(Conversation)
        .where(
            Conversation.tenant_id == current_user.tenant_id,
            Conversation.user_id == current_user.user_id,
        )
        .order_by(Conversation.updated_at.desc())
        .offset(offset)
        .limit(limit)
    )
    rows = list(result.scalars().all())
    return [
        ConversationSummaryResponse(
            id=row.id,
            title=row.title,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
        for row in rows
    ]


@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_permission(Permission.CHAT_QUERY)),
    db: AsyncSession = Depends(get_db),
) -> ConversationDetailResponse:
    conv = await db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.tenant_id == current_user.tenant_id,
            Conversation.user_id == current_user.user_id,
        )
    )
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    msgs_result = await db.execute(
        select(Message)
        .where(
            Message.conversation_id == conv.id,
            Message.tenant_id == current_user.tenant_id,
        )
        .order_by(Message.created_at.asc())
    )
    msgs = list(msgs_result.scalars().all())
    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[
            MessageResponse(
                id=m.id,
                role=m.role,
                content=m.content,
                route=m.route,
                citations=m.citations,
                tool_calls=m.tool_calls,
                token_usage=m.token_usage,
                created_at=m.created_at,
            )
            for m in msgs
        ],
    )
