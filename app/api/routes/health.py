from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
)

from app.db.session import get_db


router = APIRouter(
    prefix="/health",
    tags=["health"],
)


@router.get("/live")
async def liveness() -> dict[str, str]:
    """
    Liveness probe.

    This endpoint only confirms that the application
    process is running.

    It intentionally does not access the database
    or external services.
    """

    return {
        "status": "ok",
    }


@router.get("/ready")
async def readiness(
    db: AsyncSession = Depends(
        get_db
    ),
) -> dict[str, str]:
    """
    Readiness probe.

    The application is considered ready only when
    the database is reachable.
    """

    try:

        await db.execute(
            text("SELECT 1")
        )

    except Exception as exc:

        raise HTTPException(
            status_code=(
                status.HTTP_503_SERVICE_UNAVAILABLE
            ),
            detail={
                "status": "not_ready",
                "reason": "database_unavailable",
            },
        ) from exc

    return {
        "status": "ready",
    }