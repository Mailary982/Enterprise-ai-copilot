from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import cast

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ExceptionHandler

from app.api.errors import (
    AppError,
    app_error_handler,
    unexpected_error_handler,
)
from app.api.middleware import (
    RequestIDMiddleware,
    RequestLoggingMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
)
from app.api.routes.approvals import (
    router as approvals_router,
)
from app.api.routes.chat import (
    router as chat_router,
)
from app.api.routes.conversations import (
    router as conversations_router,
)
from app.api.routes.documents import (
    router as documents_router,
)
from app.api.routes.feedback import (
    router as feedback_router,
)
from app.api.routes.health import (
    router as health_router,
)
from app.api.routes.observability import (
    router as observability_router,
)
from app.api.routes.reports import (
    router as reports_router,
)
from app.auth.routes import (
    router as auth_router,
)
from app.logging_config import (
    configure_logging,
)

configure_logging()


@asynccontextmanager
async def lifespan(
    app: FastAPI,
) -> AsyncIterator[None]:
    yield


app = FastAPI(
    title="Enterprise AI Copilot",
    description=("Enterprise AI Knowledge and Operations Copilot"),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(
    AppError,
    cast(ExceptionHandler, app_error_handler),
)

app.add_exception_handler(
    Exception,
    unexpected_error_handler,
)


app.add_middleware(RequestSizeLimitMiddleware)

app.add_middleware(SecurityHeadersMiddleware)

app.add_middleware(RequestLoggingMiddleware)

app.add_middleware(RequestIDMiddleware)


app.include_router(health_router)

app.include_router(auth_router)

app.include_router(chat_router)

app.include_router(documents_router)

app.include_router(conversations_router)

app.include_router(feedback_router)

app.include_router(reports_router)

app.include_router(approvals_router)

app.include_router(observability_router)
