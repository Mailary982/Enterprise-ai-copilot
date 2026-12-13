from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from langgraph.graph import END, START, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.guardrails import detect_prompt_injection, sanitize_untrusted_text
from app.agents.router import (
    classify_intent,
    extract_email_recipient,
    extract_math_expression,
)
from app.agents.state import AgentState
from app.auth.rbac import Permission
from app.auth.schemas import AuthenticatedUser
from app.config.settings import get_settings
from app.observability.metrics import get_metrics_registry
from app.rag.schemas import Citation, RetrievedEvidence
from app.rag.service import INSUFFICIENT_EVIDENCE_RESPONSE, RAGService
from app.tools.audit import record_audit_event, record_tool_execution
from app.tools.base import ToolPermissionError
from app.tools.calculator import CalculatorTool
from app.tools.notification import NotificationTool
from app.tools.report_generator import ReportGeneratorTool
from app.tools.sql_analytics import SQLAnalyticsTool

logger = logging.getLogger(__name__)


class CopilotOrchestrator:
    """
    Controlled, stateful LangGraph orchestrator for the Enterprise AI Copilot.

    Graph topology:
      START
        -> authorize_and_guard
        -> (refuse -> finalize_and_audit)
        | (classify_route -> execute_tools -> synthesize_response
           -> validate_grounding -> finalize_and_audit)
      -> END
    """

    def __init__(
        self,
        session: AsyncSession,
        rag_service: RAGService | None = None,
    ) -> None:
        self.session = session
        self.rag_service = rag_service or RAGService(session=session)
        self.calculator_tool = CalculatorTool()
        self.sql_tool = SQLAnalyticsTool(session=session)
        self.report_tool = ReportGeneratorTool(session=session)
        self.notification_tool = NotificationTool(session=session)
        self.settings = get_settings()
        self.graph = self._build_graph()

    def _build_graph(self) -> Any:
        builder: StateGraph[AgentState] = StateGraph(AgentState)
        builder.add_node("authorize_and_guard", self._node_authorize_and_guard)
        builder.add_node("classify_route", self._node_classify_route)
        builder.add_node("execute_tools", self._node_execute_tools)
        builder.add_node("synthesize_response", self._node_synthesize_response)
        builder.add_node("validate_grounding", self._node_validate_grounding)
        builder.add_node("finalize_and_audit", self._node_finalize_and_audit)

        builder.add_edge(START, "authorize_and_guard")
        builder.add_conditional_edges(
            "authorize_and_guard",
            self._after_guard,
            {
                "refuse": "finalize_and_audit",
                "continue": "classify_route",
            },
        )
        builder.add_edge("classify_route", "execute_tools")
        builder.add_edge("execute_tools", "synthesize_response")
        builder.add_edge("synthesize_response", "validate_grounding")
        builder.add_edge("validate_grounding", "finalize_and_audit")
        builder.add_edge("finalize_and_audit", END)
        return builder.compile()

    @staticmethod
    def _after_guard(state: AgentState) -> str:
        if state.get("route") == "refuse":
            return "refuse"
        return "continue"

    async def _node_authorize_and_guard(self, state: AgentState) -> dict[str, Any]:
        user = state["user"]
        question = state["question"].strip()

        if not user.can(Permission.CHAT_QUERY):
            await record_audit_event(
                self.session,
                tenant_id=user.tenant_id,
                actor_id=user.user_id,
                event_type="chat.denied",
                target="chat",
                outcome="denied",
                request_id=state.get("request_id"),
                details={"role": user.role},
            )
            return {
                "route": "refuse",
                "blocked_reason": "User lacks chat:query permission.",
                "answer": "You do not have permission to submit chat queries.",
                "citations": [],
            }

        injection_reason = detect_prompt_injection(question)
        if injection_reason is not None:
            await record_audit_event(
                self.session,
                tenant_id=user.tenant_id,
                actor_id=user.user_id,
                event_type="security.prompt_injection_blocked",
                target="chat",
                outcome="denied",
                request_id=state.get("request_id"),
                details={"reason": injection_reason},
            )
            return {
                "route": "refuse",
                "blocked_reason": injection_reason,
                "answer": (
                    "Request blocked by security policy: attempts to override instructions, "
                    "reveal restricted secrets, or bypass tenant boundaries are not permitted."
                ),
                "citations": [],
                "validation_findings": [injection_reason],
            }

        return {
            "question": question,
            "iterations": state.get("iterations", 0) + 1,
            "tool_calls": [],
            "validation_findings": [],
        }

    async def _node_classify_route(self, state: AgentState) -> dict[str, Any]:
        route = classify_intent(state["question"])
        get_metrics_registry().record_route(route)
        return {"route": route}

    async def _record_tool(
        self,
        *,
        user: AuthenticatedUser,
        conversation_id: uuid.UUID | None,
        tool_name: str,
        status: str,
        latency_ms: float,
        input_hash: str,
        summary: str,
        error: str | None = None,
    ) -> dict[str, Any]:
        get_metrics_registry().record_tool_call(tool_name, status)
        await record_tool_execution(
            self.session,
            tenant_id=user.tenant_id,
            conversation_id=conversation_id,
            user_id=user.user_id,
            tool_name=tool_name,
            input_hash=input_hash,
            status=status,
            latency_ms=latency_ms,
            error_message=error,
        )
        return {
            "tool_name": tool_name,
            "status": status,
            "latency_ms": latency_ms,
            "summary": summary,
            "error": error,
        }

    async def _node_execute_tools(self, state: AgentState) -> dict[str, Any]:
        route = state.get("route", "rag")
        user = state["user"]
        question = state["question"]
        conversation_id = state.get("conversation_id")
        tool_calls: list[dict[str, Any]] = list(state.get("tool_calls", []))
        evidence: list[RetrievedEvidence] = []
        sql_rows: list[dict[str, Any]] = []
        sql_query: str | None = None
        report_id: str | None = None
        approval_status: str | None = None
        approval_request_id: str | None = None
        direct_answer: str | None = None
        direct_citations: list[Citation] = []
        metrics = get_metrics_registry()

        if route == "calculator":
            expr = extract_math_expression(question)
            try:
                res = await self.calculator_tool.execute(user=user, expression=expr)
                tool_calls.append(
                    await self._record_tool(
                        user=user,
                        conversation_id=conversation_id,
                        tool_name=res.tool_name,
                        status=res.status,
                        latency_ms=res.latency_ms,
                        input_hash=res.input_hash,
                        summary=res.summary,
                        error=res.error,
                    )
                )
                if res.status == "success":
                    direct_answer = f"Calculation result: {res.summary}"
                else:
                    direct_answer = f"Unable to evaluate calculation: {res.error}"
            except ToolPermissionError as exc:
                tool_calls.append(
                    await self._record_tool(
                        user=user,
                        conversation_id=conversation_id,
                        tool_name=self.calculator_tool.name,
                        status="denied",
                        latency_ms=0.0,
                        input_hash="",
                        summary=str(exc),
                        error=str(exc),
                    )
                )
                direct_answer = str(exc)

        elif route == "rag":
            rag_start = time.perf_counter()
            try:
                answer, citations = await self.rag_service.answer(
                    question=question,
                    tenant_id=user.tenant_id,
                )
                rag_ms = round((time.perf_counter() - rag_start) * 1000.0, 2)
                metrics.record_retrieval_latency(rag_ms)
                tool_calls.append(
                    await self._record_tool(
                        user=user,
                        conversation_id=conversation_id,
                        tool_name="document_search",
                        status="success",
                        latency_ms=rag_ms,
                        input_hash="",
                        summary=f"RAG completed with {len(citations)} citation(s).",
                    )
                )
                direct_answer = answer
                direct_citations = list(citations)
            except Exception as exc:
                rag_ms = round((time.perf_counter() - rag_start) * 1000.0, 2)
                tool_calls.append(
                    await self._record_tool(
                        user=user,
                        conversation_id=conversation_id,
                        tool_name="document_search",
                        status="failed",
                        latency_ms=rag_ms,
                        input_hash="",
                        summary="Document search failed.",
                        error=str(exc),
                    )
                )
                raise

        elif route in {"sql", "mixed", "report"}:
            # 1. If mixed or report, run RAG retrieval first (when permitted).
            if route in {"mixed", "report"}:
                rag_start = time.perf_counter()
                try:
                    if hasattr(self.rag_service, "_retrieve"):
                        evidence, _ = await self.rag_service._retrieve(
                            question=question,
                            tenant_id=user.tenant_id,
                        )
                    rag_ms = round((time.perf_counter() - rag_start) * 1000.0, 2)
                    metrics.record_retrieval_latency(rag_ms)
                    tool_calls.append(
                        await self._record_tool(
                            user=user,
                            conversation_id=conversation_id,
                            tool_name="document_search",
                            status="success",
                            latency_ms=rag_ms,
                            input_hash="",
                            summary=f"Retrieved {len(evidence)} evidence chunk(s).",
                        )
                    )
                except Exception as exc:
                    rag_ms = round((time.perf_counter() - rag_start) * 1000.0, 2)
                    tool_calls.append(
                        await self._record_tool(
                            user=user,
                            conversation_id=conversation_id,
                            tool_name="document_search",
                            status="failed",
                            latency_ms=rag_ms,
                            input_hash="",
                            summary="Document search failed.",
                            error=str(exc),
                        )
                    )

            # 2. Run SQL analytics (if permitted).
            sql_query = self.sql_tool.infer_sql_from_question(question)
            try:
                sql_res = await self.sql_tool.execute(user=user, sql=sql_query)
                tool_calls.append(
                    await self._record_tool(
                        user=user,
                        conversation_id=conversation_id,
                        tool_name=sql_res.tool_name,
                        status=sql_res.status,
                        latency_ms=sql_res.latency_ms,
                        input_hash=sql_res.input_hash,
                        summary=sql_res.summary,
                        error=sql_res.error,
                    )
                )
                if sql_res.status == "success":
                    sql_rows = list(sql_res.data.get("rows", []))
                elif route == "sql":
                    direct_answer = f"Structured analytics query could not run: {sql_res.error}"
            except ToolPermissionError as exc:
                tool_calls.append(
                    await self._record_tool(
                        user=user,
                        conversation_id=conversation_id,
                        tool_name=self.sql_tool.name,
                        status="denied",
                        latency_ms=0.0,
                        input_hash="",
                        summary=str(exc),
                        error=str(exc),
                    )
                )
                if route == "sql":
                    direct_answer = str(exc)

            # 3. If report route, generate and persist structured report artifact.
            if route == "report":
                try:
                    rag_summary = (
                        "\n".join(
                            f"- {sanitize_untrusted_text(item.content[:240])} "
                            f"[{item.document_name} p.{item.page_number or '?'}]"
                            for item in evidence[:3]
                        )
                        if evidence
                        else "Generated from structured enterprise analytics records."
                    )
                    cit_dicts = [
                        {
                            "document_id": str(item.document_id),
                            "document_name": item.document_name,
                            "chunk_id": str(item.chunk_id),
                            "page_number": item.page_number,
                        }
                        for item in evidence
                    ]
                    rep_res = await self.report_tool.execute(
                        user=user,
                        title="Enterprise Risk & Operations Report",
                        topic=question,
                        rag_summary=rag_summary,
                        sql_rows=sql_rows,
                        citations=cit_dicts,
                    )
                    tool_calls.append(
                        await self._record_tool(
                            user=user,
                            conversation_id=conversation_id,
                            tool_name=rep_res.tool_name,
                            status=rep_res.status,
                            latency_ms=rep_res.latency_ms,
                            input_hash=rep_res.input_hash,
                            summary=rep_res.summary,
                            error=rep_res.error,
                        )
                    )
                    report_id = str(rep_res.data.get("report_id"))
                    direct_answer = (
                        f"Generated report '{rep_res.data.get('title')}' (ID: {report_id}).\n\n"
                        f"{rep_res.data.get('content', '')}"
                    )
                    direct_citations = [
                        Citation(
                            document_id=item.document_id,
                            document_name=item.document_name,
                            chunk_id=item.chunk_id,
                            page_number=item.page_number,
                            vector_distance=item.vector_distance,
                            lexical_score=item.lexical_score,
                            rrf_score=item.rrf_score,
                            rerank_score=item.rerank_score,
                        )
                        for item in evidence
                    ]
                except ToolPermissionError as exc:
                    tool_calls.append(
                        await self._record_tool(
                            user=user,
                            conversation_id=conversation_id,
                            tool_name=self.report_tool.name,
                            status="denied",
                            latency_ms=0.0,
                            input_hash="",
                            summary=str(exc),
                            error=str(exc),
                        )
                    )
                    direct_answer = str(exc)

        elif route == "notification":
            recipient = extract_email_recipient(question)
            try:
                notif_res = await self.notification_tool.request_approval(
                    user=user,
                    recipient=recipient,
                    subject="Enterprise AI Copilot Report Notification",
                    body=question,
                    conversation_id=conversation_id,
                )
                tool_calls.append(
                    await self._record_tool(
                        user=user,
                        conversation_id=conversation_id,
                        tool_name=notif_res.tool_name,
                        status=notif_res.status,
                        latency_ms=notif_res.latency_ms,
                        input_hash=notif_res.input_hash,
                        summary=notif_res.summary,
                        error=notif_res.error,
                    )
                )
                approval_status = "pending_approval"
                approval_request_id = (
                    str(notif_res.approval_request_id)
                    if notif_res.approval_request_id
                    else None
                )
                direct_answer = (
                    f"Human approval is required before sending external notifications. "
                    f"Created approval request {approval_request_id} for {recipient}."
                )
            except ToolPermissionError as exc:
                tool_calls.append(
                    await self._record_tool(
                        user=user,
                        conversation_id=conversation_id,
                        tool_name=self.notification_tool.name,
                        status="denied",
                        latency_ms=0.0,
                        input_hash="",
                        summary=str(exc),
                        error=str(exc),
                    )
                )
                direct_answer = str(exc)

        return {
            "retrieved_evidence": evidence,
            "sql_query": sql_query,
            "sql_rows": sql_rows,
            "tool_calls": tool_calls,
            "report_id": report_id,
            "approval_status": approval_status,
            "approval_request_id": approval_request_id,
            "answer": direct_answer or "",
            "citations": direct_citations,
        }

    async def _node_synthesize_response(self, state: AgentState) -> dict[str, Any]:
        if state.get("answer"):
            return {}

        route = state.get("route", "rag")
        evidence = state.get("retrieved_evidence", [])
        sql_rows = state.get("sql_rows", [])

        parts: list[str] = []
        citations: list[Citation] = []

        if evidence:
            parts.append("Document Evidence:")
            for idx, item in enumerate(evidence, start=1):
                snippet = sanitize_untrusted_text(" ".join(item.content.split())[:260])
                parts.append(f"- [Evidence {idx}] ({item.document_name}): {snippet}")
                citations.append(
                    Citation(
                        document_id=item.document_id,
                        document_name=item.document_name,
                        chunk_id=item.chunk_id,
                        page_number=item.page_number,
                        vector_distance=item.vector_distance,
                        lexical_score=item.lexical_score,
                        rrf_score=item.rrf_score,
                        rerank_score=item.rerank_score,
                    )
                )

        if sql_rows:
            parts.append(f"Structured Analytics ({len(sql_rows)} row(s)):")
            for row in sql_rows[:10]:
                formatted = ", ".join(f"{k}={v}" for k, v in row.items())
                parts.append(f"- {formatted}")
        elif route in {"sql", "mixed"}:
            parts.append("No matching structured business records were found for your tenant.")

        if not parts:
            return {
                "answer": INSUFFICIENT_EVIDENCE_RESPONSE,
                "citations": [],
            }

        return {
            "answer": "\n".join(parts),
            "citations": citations,
        }

    async def _node_validate_grounding(self, state: AgentState) -> dict[str, Any]:
        findings = list(state.get("validation_findings", []))
        answer = state.get("answer", "")
        citations = state.get("citations", [])

        if state.get("route") == "rag" and not answer.strip():
            findings.append("empty_answer_replaced")
            return {
                "answer": INSUFFICIENT_EVIDENCE_RESPONSE,
                "citations": [],
                "validation_findings": findings,
            }

        if citations:
            findings.append(f"verified_{len(citations)}_citations")

        return {"validation_findings": findings}

    async def _node_finalize_and_audit(self, state: AgentState) -> dict[str, Any]:
        user = state["user"]
        route = state.get("route", "rag")
        answer = state.get("answer", "")
        prompt_tokens = max(1, len(state.get("question", "").split()) * 2)
        completion_tokens = max(1, len(answer.split()) * 2)

        cost = get_metrics_registry().record_llm_usage(
            latency_ms=0.0,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

        await record_audit_event(
            self.session,
            tenant_id=user.tenant_id,
            actor_id=user.user_id,
            event_type=f"copilot.query.{route}",
            target=f"conversation:{state.get('conversation_id') or 'ephemeral'}",
            outcome="denied" if route == "refuse" else "success",
            request_id=state.get("request_id"),
            details={
                "route": route,
                "citation_count": len(state.get("citations", [])),
                "tool_call_count": len(state.get("tool_calls", [])),
                "approval_request_id": state.get("approval_request_id"),
            },
        )

        return {
            "token_usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
                "estimated_cost_usd": round(cost, 6),
            }
        }

    async def run(
        self,
        *,
        question: str,
        user: AuthenticatedUser,
        conversation_id: uuid.UUID | None = None,
        request_id: str | None = None,
    ) -> AgentState:
        """Execute the controlled LangGraph copilot workflow."""
        initial_state: AgentState = {
            "user": user,
            "tenant_id": user.tenant_id,
            "user_id": user.user_id,
            "conversation_id": conversation_id,
            "request_id": request_id,
            "question": question,
            "iterations": 0,
            "max_iterations": self.settings.agent_max_iterations,
            "retry_count": 0,
            "max_retries": self.settings.agent_max_retries,
        }
        result: AgentState = await self.graph.ainvoke(initial_state)
        return result
