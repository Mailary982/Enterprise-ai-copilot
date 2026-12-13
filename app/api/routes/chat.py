from __future__ import annotations

import json
import logging
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import CopilotOrchestrator
from app.api.rate_limit_dependencies import check_chat_rate_limit
from app.auth.dependencies import get_current_user
from app.auth.schemas import AuthenticatedUser
from app.db.session import get_db
from app.models.workflow import Conversation, Message
from app.rag.service import RAGService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/chat",
    tags=["chat"],
)


class ChatBodyRequest(BaseModel):
    """Optional JSON body for POST /chat and POST /chat/stream."""

    question: str | None = Field(default=None, min_length=1, max_length=4000)
    conversation_id: uuid.UUID | None = None


def _sse_event(payload: dict[str, object]) -> str:
    return "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"


def _resolve_question(
    query_question: str | None,
    body: ChatBodyRequest | None,
) -> tuple[str, uuid.UUID | None]:
    raw_question = (
        query_question if query_question is not None else (body.question if body else None)
    )
    if raw_question is None or not raw_question.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="A non-empty question is required.",
        )
    conversation_id = body.conversation_id if body else None
    return raw_question.strip(), conversation_id


def _is_real_db_session(db: AsyncSession | None) -> bool:
    return db is not None and hasattr(db, "add") and hasattr(db, "commit") and hasattr(db, "scalar")


async def _ensure_conversation(
    db: AsyncSession,
    *,
    user: AuthenticatedUser,
    conversation_id: uuid.UUID | None,
    question: str,
) -> uuid.UUID:
    if conversation_id is not None:
        existing = await db.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.tenant_id == user.tenant_id,
                Conversation.user_id == user.user_id,
            )
        )
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )
        return existing.id

    conv = Conversation(
        id=uuid.uuid4(),
        tenant_id=user.tenant_id,
        user_id=user.user_id,
        title=question[:120],
    )
    db.add(conv)
    await db.commit()
    return conv.id


async def _persist_turn(
    db: AsyncSession,
    *,
    user: AuthenticatedUser,
    conversation_id: uuid.UUID,
    question: str,
    answer: str,
    route: str,
    citations: list[dict[str, object]],
    tool_calls: list[dict[str, object]],
    token_usage: dict[str, object],
) -> uuid.UUID:
    user_msg = Message(
        id=uuid.uuid4(),
        conversation_id=conversation_id,
        tenant_id=user.tenant_id,
        role="user",
        content=question,
        route=route,
    )
    assistant_msg_id = uuid.uuid4()
    assistant_msg = Message(
        id=assistant_msg_id,
        conversation_id=conversation_id,
        tenant_id=user.tenant_id,
        role="assistant",
        content=answer,
        route=route,
        token_usage=token_usage,
        citations=citations,
        tool_calls=tool_calls,
    )
    db.add(user_msg)
    db.add(assistant_msg)
    await db.commit()
    return assistant_msg_id


@router.post(
    "",
    dependencies=[
        Depends(check_chat_rate_limit),
    ],
)
async def chat(
    request: Request,
    question: str | None = Query(
        default=None,
        min_length=1,
        max_length=4000,
    ),
    body: ChatBodyRequest | None = Body(default=None),
    current_user: AuthenticatedUser = Depends(
        get_current_user,
    ),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    resolved_question, requested_conv_id = _resolve_question(question, body)

    service = RAGService(session=db)
    orchestrator = CopilotOrchestrator(session=db, rag_service=service)

    conv_id: uuid.UUID | None = requested_conv_id
    if _is_real_db_session(db) and requested_conv_id is not None:
        conv_id = await _ensure_conversation(
            db,
            user=current_user,
            conversation_id=requested_conv_id,
            question=resolved_question,
        )

    state = await orchestrator.run(
        question=resolved_question,
        user=current_user,
        conversation_id=conv_id,
        request_id=getattr(request.state, "request_id", None),
    )

    answer = state.get("answer", "")
    citations_payload: list[dict[str, object]] = [
        citation.model_dump(mode="json") for citation in state.get("citations", [])
    ]
    tool_calls_payload = list(state.get("tool_calls", []))
    token_usage_payload = dict(state.get("token_usage", {}))
    route = state.get("route", "rag")

    message_id: uuid.UUID | None = None
    if _is_real_db_session(db):
        try:
            if conv_id is None:
                conv_id = await _ensure_conversation(
                    db,
                    user=current_user,
                    conversation_id=None,
                    question=resolved_question,
                )
            message_id = await _persist_turn(
                db,
                user=current_user,
                conversation_id=conv_id,
                question=resolved_question,
                answer=answer,
                route=route,
                citations=citations_payload,
                tool_calls=tool_calls_payload,
                token_usage=token_usage_payload,
            )
        except Exception as exc:
            logger.warning("chat_history_persist_skipped error=%s", exc)

    return {
        "answer": answer,
        "citations": citations_payload,
        "route": route,
        "conversation_id": str(conv_id) if conv_id else None,
        "message_id": str(message_id) if message_id else None,
        "tool_calls": tool_calls_payload,
        "approval_status": state.get("approval_status"),
        "approval_request_id": state.get("approval_request_id"),
        "report_id": state.get("report_id"),
        "token_usage": token_usage_payload,
    }


@router.post(
    "/stream",
    dependencies=[
        Depends(check_chat_rate_limit),
    ],
)
async def chat_stream(
    request: Request,
    question: str | None = Query(
        default=None,
        min_length=1,
        max_length=4000,
    ),
    body: ChatBodyRequest | None = Body(default=None),
    current_user: AuthenticatedUser = Depends(
        get_current_user,
    ),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    resolved_question, requested_conv_id = _resolve_question(question, body)

    service = RAGService(session=db)
    orchestrator = CopilotOrchestrator(session=db, rag_service=service)

    async def event_stream() -> AsyncIterator[str]:
        try:
            conv_id: uuid.UUID | None = requested_conv_id
            if _is_real_db_session(db):
                conv_id = await _ensure_conversation(
                    db,
                    user=current_user,
                    conversation_id=requested_conv_id,
                    question=resolved_question,
                )

            from app.agents.guardrails import detect_prompt_injection
            from app.agents.router import classify_intent

            if (
                detect_prompt_injection(resolved_question) is None
                and classify_intent(resolved_question) == "rag"
            ):
                yield _sse_event({"type": "route", "route": "rag"})
                full_answer = ""
                citations_payload: list[dict[str, object]] = []

                async for event in service.answer_stream(
                    question=resolved_question,
                    tenant_id=current_user.tenant_id,
                ):
                    if event.get("type") == "token" and isinstance(event.get("text"), str):
                        full_answer += str(event["text"])
                    if event.get("type") == "citations":
                        citations = event.get("citations")
                        if isinstance(citations, list):
                            citations_payload = [
                                item for item in citations if isinstance(item, dict)
                            ]
                    yield _sse_event(event)

                if _is_real_db_session(db) and conv_id is not None and full_answer:
                    msg_id = await _persist_turn(
                        db,
                        user=current_user,
                        conversation_id=conv_id,
                        question=resolved_question,
                        answer=full_answer,
                        route="rag",
                        citations=citations_payload,
                        tool_calls=[{"tool_name": "document_search", "status": "success"}],
                        token_usage={},
                    )
                    yield _sse_event(
                        {
                            "type": "metadata",
                            "conversation_id": str(conv_id),
                            "message_id": str(msg_id),
                            "route": "rag",
                        }
                    )
                return

            state = await orchestrator.run(
                question=resolved_question,
                user=current_user,
                conversation_id=conv_id,
                request_id=getattr(request.state, "request_id", None),
            )
            route = state.get("route", "rag")
            answer = state.get("answer", "")
            citations_payload = [
                citation.model_dump(mode="json") for citation in state.get("citations", [])
            ]
            tool_calls_payload = list(state.get("tool_calls", []))
            token_usage_payload = dict(state.get("token_usage", {}))

            yield _sse_event({"type": "route", "route": route})
            for tool_call in tool_calls_payload:
                yield _sse_event({"type": "tool", "tool": tool_call})

            if answer:
                yield _sse_event({"type": "token", "text": answer})

            yield _sse_event({"type": "citations", "citations": citations_payload})

            if state.get("approval_request_id"):
                yield _sse_event(
                    {
                        "type": "approval",
                        "approval_request_id": state.get("approval_request_id"),
                        "approval_status": state.get("approval_status"),
                    }
                )

            message_id: uuid.UUID | None = None
            if _is_real_db_session(db) and conv_id is not None:
                message_id = await _persist_turn(
                    db,
                    user=current_user,
                    conversation_id=conv_id,
                    question=resolved_question,
                    answer=answer,
                    route=route,
                    citations=citations_payload,
                    tool_calls=tool_calls_payload,
                    token_usage=token_usage_payload,
                )

            yield _sse_event(
                {
                    "type": "metadata",
                    "conversation_id": str(conv_id) if conv_id else None,
                    "message_id": str(message_id) if message_id else None,
                    "route": route,
                    "tool_calls": tool_calls_payload,
                    "approval_request_id": state.get("approval_request_id"),
                    "report_id": state.get("report_id"),
                }
            )
            yield _sse_event({"type": "done"})

        except Exception:
            logger.exception(
                "chat_stream_failed",
                extra={
                    "event": "chat_stream_failed",
                    "tenant_id": str(current_user.tenant_id),
                },
            )
            yield _sse_event(
                {
                    "type": "error",
                    "message": "The AI service is temporarily unavailable. Please try again later.",
                }
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
