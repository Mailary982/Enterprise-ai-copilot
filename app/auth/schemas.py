import uuid

from pydantic import BaseModel, Field, model_validator

from app.auth.rbac import Permission, get_permissions_for_role, has_permission, resolve_role


class LoginRequest(BaseModel):
    email: str = Field(
        min_length=3,
        max_length=255,
    )

    password: str = Field(
        min_length=1,
        max_length=128,
    )


class TokenResponse(BaseModel):
    access_token: str

    token_type: str = "bearer"


class SessionResponse(TokenResponse):
    """Authenticated session metadata returned by /auth/session."""

    user_id: uuid.UUID
    tenant_id: uuid.UUID
    email: str
    role: str
    is_admin: bool


class AuthenticatedUser(BaseModel):
    user_id: uuid.UUID

    tenant_id: uuid.UUID

    email: str

    is_admin: bool = False

    role: str = "member"

    @model_validator(mode="after")
    def _sync_role_with_admin(self) -> "AuthenticatedUser":
        resolved = resolve_role(role=self.role, is_admin=self.is_admin)
        self.role = resolved.value
        if resolved.value == "admin":
            self.is_admin = True
        return self

    def permissions(self) -> frozenset[Permission]:
        return get_permissions_for_role(role=self.role, is_admin=self.is_admin)

    def can(self, permission: Permission) -> bool:
        return has_permission(role=self.role, permission=permission, is_admin=self.is_admin)
