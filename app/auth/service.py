import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.password import (
    hash_password,
    verify_password,
)
from app.auth.rbac import resolve_role
from app.models.user import User


class UserAlreadyExistsError(Exception):
    """
    Raised when attempting to create a user
    with an email that already exists within
    the tenant.
    """


class InvalidCredentialsError(Exception):
    """
    Raised when authentication credentials
    are invalid.
    """


async def create_user(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    email: str,
    password: str,
    is_admin: bool = False,
    role: str | None = None,
) -> User:

    normalized_email = (
        email.strip().lower()
    )

    existing_user = await session.scalar(
        select(User).where(
            User.tenant_id == tenant_id,
            User.email == normalized_email,
        )
    )

    if existing_user is not None:
        raise UserAlreadyExistsError(
            "A user with this email already exists "
            "within this tenant."
        )

    effective_role = resolve_role(role=role, is_admin=is_admin)

    user = User(
        tenant_id=tenant_id,
        email=normalized_email,
        password_hash=hash_password(
            password
        ),
        is_active=True,
        is_admin=effective_role.value == "admin" or is_admin,
        role=effective_role.value,
    )

    session.add(user)

    await session.commit()

    await session.refresh(user)

    return user


async def authenticate_user(
    session: AsyncSession,
    email: str,
    password: str,
) -> User:

    normalized_email = (
        email.strip().lower()
    )

    user = await session.scalar(
        select(User).where(
            User.email == normalized_email
        )
    )

    if user is None:
        raise InvalidCredentialsError(
            "Invalid email or password."
        )

    if not user.is_active:
        raise InvalidCredentialsError(
            "Invalid email or password."
        )

    if not verify_password(
        password,
        user.password_hash,
    ):
        raise InvalidCredentialsError(
            "Invalid email or password."
        )

    return user