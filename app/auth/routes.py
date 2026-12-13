from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.rate_limit_dependencies import (
    check_auth_rate_limit,
)
from app.auth.dependencies import get_current_user
from app.auth.jwt import create_access_token
from app.auth.rbac import resolve_role
from app.auth.schemas import (
    AuthenticatedUser,
    LoginRequest,
    SessionResponse,
    TokenResponse,
)
from app.auth.service import (
    InvalidCredentialsError,
    authenticate_user,
)
from app.db.session import get_db


router = APIRouter(
    prefix="/auth",
    tags=["authentication"],
)


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[
        Depends(check_auth_rate_limit)
    ],
)
async def login(
    request: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:

    try:

        user = await authenticate_user(
            session=db,
            email=request.email,
            password=request.password,
        )

    except InvalidCredentialsError as exc:

        raise HTTPException(
            status_code=(
                status.HTTP_401_UNAUTHORIZED
            ),
            detail=(
                "Invalid email or password."
            ),
            headers={
                "WWW-Authenticate": "Bearer"
            },
        ) from exc

    access_token = create_access_token(
        user_id=str(user.id),
        tenant_id=str(user.tenant_id),
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
    )


@router.post(
    "/session",
    response_model=SessionResponse,
    dependencies=[
        Depends(check_auth_rate_limit)
    ],
)
async def create_session(
    request: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> SessionResponse:
    """Authenticate and establish an application session with role metadata."""
    try:
        user = await authenticate_user(
            session=db,
            email=request.email,
            password=request.password,
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    resolved_role = resolve_role(
        role=getattr(user, "role", None),
        is_admin=user.is_admin,
    )
    access_token = create_access_token(
        user_id=str(user.id),
        tenant_id=str(user.tenant_id),
    )
    return SessionResponse(
        access_token=access_token,
        token_type="bearer",
        user_id=user.id,
        tenant_id=user.tenant_id,
        email=user.email,
        role=resolved_role.value,
        is_admin=user.is_admin,
    )


@router.get("/me", response_model=AuthenticatedUser)
async def get_me(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Return the authenticated user's identity, tenant, and role."""
    return current_user