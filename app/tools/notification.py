from __future__ import annotations

import re
import time
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.rbac import Permission
from app.auth.schemas import AuthenticatedUser
from app.models.workflow import ApprovalRequest
from app.tools.audit import record_audit_event
from app.tools.base import (
    BaseTool,
    ToolResult,
    ToolValidationError,
    compute_input_hash,
)

_RECIPIENT_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_ALLOWED_CHANNELS = frozenset({"email", "finance_notification", "slack_alert"})


class NotificationTool(BaseTool):
    """
    High-risk external notification/email tool gated by RBAC AND human approval.
    """

    name = "notification_send"
    description = "Prepare an external email/notification (requires human approval before sending)."
    risk_level = "high"
    required_permission = Permission.TOOL_NOTIFICATION_SEND
    requires_approval = True

    def __init__(self, session: AsyncSession | None = None) -> None:
        self.session = session

    @staticmethod
    def validate_payload(recipient: str, subject: str, body: str, channel: str = "email") -> None:
        if channel not in _ALLOWED_CHANNELS:
            raise ToolValidationError(f"Unsupported notification channel: {channel}")
        if not _RECIPIENT_RE.match(recipient.strip()):
            raise ToolValidationError("Invalid recipient email address.")
        if not subject.strip() or len(subject.strip()) > 200:
            raise ToolValidationError("Subject must be between 1 and 200 characters.")
        if not body.strip():
            raise ToolValidationError("Notification body must not be empty.")

    async def request_approval(
        self,
        user: AuthenticatedUser,
        *,
        recipient: str,
        subject: str,
        body: str,
        channel: str = "email",
        conversation_id: uuid.UUID | None = None,
    ) -> ToolResult:
        """Create a pending ApprovalRequest instead of sending immediately."""
        start = time.perf_counter()
        payload: dict[str, Any] = {
            "recipient": recipient.strip(),
            "subject": subject.strip(),
            "body": body.strip(),
            "channel": channel,
        }
        input_hash = compute_input_hash(payload)
        self.authorize(user)
        self.validate_payload(recipient=recipient, subject=subject, body=body, channel=channel)

        approval_id = uuid.uuid4()
        summary = f"Send {channel} to {recipient.strip()} with subject '{subject.strip()}'"

        if self.session is not None and hasattr(self.session, "add"):
            approval = ApprovalRequest(
                id=approval_id,
                tenant_id=user.tenant_id,
                conversation_id=conversation_id,
                requested_by=user.user_id,
                action_type="external_notification",
                tool_name=self.name,
                summary=summary,
                payload=payload,
                status="pending",
            )
            self.session.add(approval)
            await self.session.commit()

        await record_audit_event(
            self.session,
            tenant_id=user.tenant_id,
            actor_id=user.user_id,
            event_type="approval.requested",
            target=f"approval:{approval_id}",
            outcome="pending",
            details={"tool_name": self.name, "recipient": recipient.strip(), "channel": channel},
        )

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return ToolResult(
            tool_name=self.name,
            status="pending_approval",
            summary=f"Human approval required before sending notification ({approval_id}).",
            data={"approval_id": str(approval_id), "summary": summary, **payload},
            latency_ms=latency_ms,
            input_hash=input_hash,
            approval_request_id=approval_id,
        )

    @staticmethod
    async def execute_approved(payload: dict[str, Any]) -> dict[str, Any]:
        """Execute an already-approved notification payload (controlled delivery sink)."""
        return {
            "delivered": True,
            "channel": payload.get("channel", "email"),
            "recipient": payload.get("recipient"),
            "subject": payload.get("subject"),
            "delivered_at": datetime.now(UTC).isoformat(),
        }
