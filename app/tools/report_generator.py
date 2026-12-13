from __future__ import annotations

import time
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.rbac import Permission
from app.auth.schemas import AuthenticatedUser
from app.ingestion.storage.base import ObjectStorage
from app.ingestion.storage.factory import get_object_storage
from app.models.workflow import ReportTask
from app.tools.audit import record_audit_event
from app.tools.base import (
    BaseTool,
    ToolResult,
    ToolValidationError,
    compute_input_hash,
)


class ReportGeneratorTool(BaseTool):
    """Generates structured evidence-backed reports and persists artifacts."""

    name = "report_generator"
    description = "Generate a structured markdown report from retrieved evidence and SQL analytics."
    risk_level = "medium"
    required_permission = Permission.TOOL_REPORT_GENERATE
    requires_approval = False

    def __init__(
        self,
        session: AsyncSession | None = None,
        storage: ObjectStorage | None = None,
    ) -> None:
        self.session = session
        self.storage = storage or get_object_storage()

    @staticmethod
    def build_markdown_report(
        *,
        title: str,
        topic: str,
        rag_summary: str | None = None,
        sql_rows: list[dict[str, Any]] | None = None,
        citations: list[dict[str, Any]] | None = None,
    ) -> str:
        sections: list[str] = [
            f"# {title.strip()}",
            "",
            f"**Topic:** {topic.strip()}",
            "",
            "## Executive Summary",
            rag_summary.strip() if rag_summary else "No document narrative supplied.",
            "",
        ]

        if sql_rows:
            sections.append("## Structured Business Data")
            headers = list(sql_rows[0].keys())
            sections.append("| " + " | ".join(headers) + " |")
            sections.append("| " + " | ".join("---" for _ in headers) + " |")
            for row in sql_rows[:50]:
                sections.append(
                    "| " + " | ".join(str(row.get(h, "")) for h in headers) + " |"
                )
            sections.append("")

        if citations:
            sections.append("## Evidence Citations")
            for idx, cit in enumerate(citations, start=1):
                doc_name = cit.get("document_name", "Unknown")
                page = cit.get("page_number", "?")
                sections.append(f"- [Evidence {idx}] {doc_name} (Page {page})")
            sections.append("")

        return "\n".join(sections)

    async def execute(
        self,
        user: AuthenticatedUser,
        *,
        title: str,
        topic: str,
        rag_summary: str | None = None,
        sql_rows: list[dict[str, Any]] | None = None,
        citations: list[dict[str, Any]] | None = None,
        report_id: uuid.UUID | None = None,
    ) -> ToolResult:
        start = time.perf_counter()
        if not title.strip() or not topic.strip():
            raise ToolValidationError("Report title and topic must not be empty.")

        input_hash = compute_input_hash(
            {"title": title, "topic": topic, "tenant_id": str(user.tenant_id)}
        )
        self.authorize(user)

        rid = report_id or uuid.uuid4()
        content = self.build_markdown_report(
            title=title,
            topic=topic,
            rag_summary=rag_summary,
            sql_rows=sql_rows,
            citations=citations,
        )

        storage_key = f"{user.tenant_id}/reports/{rid}.md"
        storage_uri = await self.storage.save(storage_key, content.encode("utf-8"))

        if self.session is not None and hasattr(self.session, "add"):
            task = ReportTask(
                id=rid,
                tenant_id=user.tenant_id,
                created_by=user.user_id,
                task_type="report_generation",
                title=title.strip()[:255],
                topic=topic.strip(),
                status="completed",
                content=content,
                storage_uri=storage_uri,
                citations=citations or [],
            )
            self.session.add(task)
            await self.session.commit()

        await record_audit_event(
            self.session,
            tenant_id=user.tenant_id,
            actor_id=user.user_id,
            event_type="report.generated",
            target=f"report:{rid}",
            outcome="success",
            details={"title": title.strip(), "storage_uri": storage_uri},
        )

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return ToolResult(
            tool_name=self.name,
            status="success",
            summary=f"Generated report '{title.strip()}' ({rid}).",
            data={
                "report_id": str(rid),
                "title": title.strip(),
                "storage_uri": storage_uri,
                "content": content,
            },
            latency_ms=latency_ms,
            input_hash=input_hash,
        )
