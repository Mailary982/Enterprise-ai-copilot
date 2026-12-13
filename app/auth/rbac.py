from __future__ import annotations

import enum


class Role(enum.StrEnum):
    """Enterprise RBAC roles within a tenant."""

    VIEWER = "viewer"
    MEMBER = "member"
    ANALYST = "analyst"
    OPERATOR = "operator"
    ADMIN = "admin"


class Permission(enum.StrEnum):
    """Fine-grained resource and tool permissions."""

    DOCUMENTS_READ = "documents:read"
    DOCUMENTS_WRITE = "documents:write"
    DOCUMENTS_DELETE = "documents:delete"
    CHAT_QUERY = "chat:query"
    FEEDBACK_WRITE = "feedback:write"
    TOOL_DOCUMENT_SEARCH = "tool:document_search"
    TOOL_CALCULATOR = "tool:calculator"
    TOOL_SQL_ANALYTICS = "tool:sql_analytics"
    TOOL_REPORT_GENERATE = "tool:report_generate"
    TOOL_NOTIFICATION_SEND = "tool:notification_send"
    APPROVAL_REVIEW = "approval:review"
    AUDIT_READ = "audit:read"
    METRICS_READ = "metrics:read"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.VIEWER: frozenset(
        {
            Permission.DOCUMENTS_READ,
            Permission.CHAT_QUERY,
            Permission.FEEDBACK_WRITE,
            Permission.TOOL_DOCUMENT_SEARCH,
            Permission.TOOL_CALCULATOR,
        }
    ),
    Role.MEMBER: frozenset(
        {
            Permission.DOCUMENTS_READ,
            Permission.DOCUMENTS_WRITE,
            Permission.DOCUMENTS_DELETE,
            Permission.CHAT_QUERY,
            Permission.FEEDBACK_WRITE,
            Permission.TOOL_DOCUMENT_SEARCH,
            Permission.TOOL_CALCULATOR,
        }
    ),
    Role.ANALYST: frozenset(
        {
            Permission.DOCUMENTS_READ,
            Permission.DOCUMENTS_WRITE,
            Permission.DOCUMENTS_DELETE,
            Permission.CHAT_QUERY,
            Permission.FEEDBACK_WRITE,
            Permission.TOOL_DOCUMENT_SEARCH,
            Permission.TOOL_CALCULATOR,
            Permission.TOOL_SQL_ANALYTICS,
            Permission.TOOL_REPORT_GENERATE,
        }
    ),
    Role.OPERATOR: frozenset(
        {
            Permission.DOCUMENTS_READ,
            Permission.DOCUMENTS_WRITE,
            Permission.DOCUMENTS_DELETE,
            Permission.CHAT_QUERY,
            Permission.FEEDBACK_WRITE,
            Permission.TOOL_DOCUMENT_SEARCH,
            Permission.TOOL_CALCULATOR,
            Permission.TOOL_SQL_ANALYTICS,
            Permission.TOOL_REPORT_GENERATE,
            Permission.TOOL_NOTIFICATION_SEND,
        }
    ),
    Role.ADMIN: frozenset(Permission),
}


def resolve_role(role: str | None, is_admin: bool = False) -> Role:
    """Resolve a user's effective role, honoring legacy is_admin flag."""
    if is_admin:
        return Role.ADMIN

    if role:
        normalized = role.strip().lower()
        for candidate in Role:
            if candidate.value == normalized:
                return candidate

    return Role.MEMBER


def get_permissions_for_role(role: str | None, is_admin: bool = False) -> frozenset[Permission]:
    """Return all permissions granted to a role."""
    resolved = resolve_role(role=role, is_admin=is_admin)
    return ROLE_PERMISSIONS[resolved]


def has_permission(
    role: str | None,
    permission: Permission,
    is_admin: bool = False,
) -> bool:
    """Check whether a role grants the specified permission."""
    return permission in get_permissions_for_role(role=role, is_admin=is_admin)
