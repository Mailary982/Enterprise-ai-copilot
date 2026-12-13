from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_permission
from app.auth.rbac import Permission
from app.auth.schemas import AuthenticatedUser
from app.db.session import get_db
from app.models.workflow import ReportTask
from app.rag.service import RAGService
from app.tools.report_generator import ReportGeneratorTool
from app.tools.sql_analytics import SQLAnalyticsTool

router = APIRouter(tags=["reports", "tasks"])


class CreateReportRequest(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    topic: str = Field(min_length=3, max_length=2000)


class ReportTaskResponse(BaseModel):
    id: uuid.UUID
    task_type: str
    title: str
    topic: str
    status: str
    content: str | None = None
    storage_uri: str | None = None
    citations: list[dict[str, object]] = Field(default_factory=list)
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


async def _run_report_job(
    report_id: uuid.UUID,
    user: AuthenticatedUser,
    title: str,
    topic: str,
) -> None:
    from app.db.session import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        task = await session.scalar(
            select(ReportTask).where(
                ReportTask.id == report_id,
                ReportTask.tenant_id == user.tenant_id,
            )
        )
        if task is None:
            return

        task.status = "running"
        await session.commit()

        try:
            rag = RAGService(session=session)
            evidence, _ = await rag._retrieve(question=topic, tenant_id=user.tenant_id)

            sql_tool = SQLAnalyticsTool(session=session)
            sql = sql_tool.infer_sql_from_question(topic)
            sql_res = await sql_tool.execute(user=user, sql=sql)
            sql_rows = list(sql_res.data.get("rows", [])) if sql_res.status == "success" else []

            rag_summary = (
                "\n".join(
                    f"- {item.content[:240]} [{item.document_name} p.{item.page_number or '?'}]"
                    for item in evidence[:3]
                )
                if evidence
                else "Compiled from enterprise structured analytics."
            )
            cit_dicts: list[dict[str, object]] = [
                {
                    "document_id": str(item.document_id),
                    "document_name": item.document_name,
                    "chunk_id": str(item.chunk_id),
                    "page_number": item.page_number,
                }
                for item in evidence
            ]

            tool = ReportGeneratorTool(session=None)
            content = tool.build_markdown_report(
                title=title,
                topic=topic,
                rag_summary=rag_summary,
                sql_rows=sql_rows,
                citations=cit_dicts,
            )
            storage_uri = await tool.storage.save(
                f"{user.tenant_id}/reports/{report_id}.md",
                content.encode("utf-8"),
            )

            task.status = "completed"
            task.content = content
            task.storage_uri = storage_uri
            task.citations = cit_dicts
            await session.commit()
        except Exception as exc:
            task.status = "failed"
            task.error_message = str(exc)
            await session.commit()


def _serialize_task(task: ReportTask) -> ReportTaskResponse:
    return ReportTaskResponse(
        id=task.id,
        task_type=task.task_type,
        title=task.title,
        topic=task.topic,
        status=task.status,
        content=task.content,
        storage_uri=task.storage_uri,
        citations=task.citations,
        error_message=task.error_message,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


@router.post("/reports", response_model=ReportTaskResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_report(
    payload: CreateReportRequest,
    background_tasks: BackgroundTasks,
    current_user: AuthenticatedUser = Depends(require_permission(Permission.TOOL_REPORT_GENERATE)),
    db: AsyncSession = Depends(get_db),
) -> ReportTaskResponse:
    report_id = uuid.uuid4()
    task = ReportTask(
        id=report_id,
        tenant_id=current_user.tenant_id,
        created_by=current_user.user_id,
        task_type="report_generation",
        title=payload.title.strip(),
        topic=payload.topic.strip(),
        status="pending",
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)

    background_tasks.add_task(
        _run_report_job,
        report_id,
        current_user,
        payload.title.strip(),
        payload.topic.strip(),
    )
    return _serialize_task(task)


@router.get("/reports", response_model=list[ReportTaskResponse])
async def list_reports(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: AuthenticatedUser = Depends(require_permission(Permission.DOCUMENTS_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[ReportTaskResponse]:
    result = await db.execute(
        select(ReportTask)
        .where(ReportTask.tenant_id == current_user.tenant_id)
        .order_by(ReportTask.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return [_serialize_task(row) for row in result.scalars().all()]


@router.get("/tasks/{task_id}", response_model=ReportTaskResponse)
async def get_task_status(
    task_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_permission(Permission.DOCUMENTS_READ)),
    db: AsyncSession = Depends(get_db),
) -> ReportTaskResponse:
    task = await db.scalar(
        select(ReportTask).where(
            ReportTask.id == task_id,
            ReportTask.tenant_id == current_user.tenant_id,
        )
    )
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found.",
        )
    return _serialize_task(task)
