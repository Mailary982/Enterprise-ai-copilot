from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.auth.rbac import Permission
from app.auth.schemas import AuthenticatedUser


class ToolPermissionError(PermissionError):
    """Raised when a user lacks permission to invoke a tool."""


class ToolValidationError(ValueError):
    """Raised when tool arguments or safety checks fail."""


@dataclass(frozen=True)
class ToolResult:
    """Standardized output returned by every enterprise copilot tool."""

    tool_name: str
    status: str  # "success" | "denied" | "failed" | "pending_approval"
    summary: str
    data: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    latency_ms: float = 0.0
    input_hash: str = ""
    approval_request_id: uuid.UUID | None = None


def compute_input_hash(payload: Any) -> str:
    """Compute a deterministic SHA-256 hash of tool inputs for audit trails."""
    serialized = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


class BaseTool:
    """Base interface for permission-controlled copilot tools."""

    name: str
    description: str
    risk_level: str  # "low" | "medium" | "high"
    required_permission: Permission
    requires_approval: bool = False

    def authorize(self, user: AuthenticatedUser) -> None:
        """Enforce RBAC permission server-side before tool execution."""
        if not user.can(self.required_permission):
            raise ToolPermissionError(
                f"Role '{user.role}' is not authorized to use tool '{self.name}' "
                f"(requires {self.required_permission.value})."
            )
