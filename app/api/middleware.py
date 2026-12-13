import logging
import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.observability.metrics import get_metrics_registry
from app.observability.tracing import (
    reset_current_trace_id,
    set_current_trace_id,
)


logger = logging.getLogger(
    "enterprise_ai_copilot.http"
)


REQUEST_ID_HEADER = "X-Request-ID"

MAX_REQUEST_BODY_BYTES = (
    10 * 1024 * 1024
)


class RequestIDMiddleware(
    BaseHTTPMiddleware
):
    """
    Adds a unique request ID to every response.

    If the client supplies a request ID,
    it is preserved.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:

        request_id = request.headers.get(
            REQUEST_ID_HEADER
        )

        if not request_id:
            request_id = str(
                uuid.uuid4()
            )

        request.state.request_id = (
            request_id
        )

        token = set_current_trace_id(request_id)
        try:
            response = await call_next(
                request
            )
        finally:
            reset_current_trace_id(token)

        response.headers[
            REQUEST_ID_HEADER
        ] = request_id

        return response


class SecurityHeadersMiddleware(
    BaseHTTPMiddleware
):
    """
    Adds baseline HTTP security headers.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:

        response = await call_next(
            request
        )

        response.headers[
            "X-Content-Type-Options"
        ] = "nosniff"

        response.headers[
            "X-Frame-Options"
        ] = "DENY"

        response.headers[
            "Referrer-Policy"
        ] = (
            "strict-origin-when-cross-origin"
        )

        response.headers[
            "Permissions-Policy"
        ] = (
            "camera=(), microphone=(), "
            "geolocation=()"
        )

        return response


class RequestSizeLimitMiddleware(
    BaseHTTPMiddleware
):
    """
    Rejects requests whose declared body
    size exceeds the maximum.

    Request bodies and sensitive headers are
    never written to logs.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:

        content_length = (
            request.headers.get(
                "content-length"
            )
        )

        if content_length is not None:

            try:

                content_length_bytes = int(
                    content_length
                )

            except ValueError:

                return JSONResponse(
                    status_code=400,
                    content={
                        "error": {
                            "code": (
                                "invalid_content_length"
                            ),
                            "message": (
                                "Invalid "
                                "Content-Length "
                                "header."
                            ),
                        }
                    },
                )

            if (
                content_length_bytes
                > MAX_REQUEST_BODY_BYTES
            ):

                request_id = (
                    request.headers.get(
                        REQUEST_ID_HEADER,
                        "-",
                    )
                )

                logger.warning(
                    (
                        "request_rejected "
                        "reason=request_too_large "
                        "method=%s path=%s "
                        "content_length=%d "
                        "request_id=%s"
                    ),
                    request.method,
                    request.url.path,
                    content_length_bytes,
                    request_id,
                    extra={
                        "event": (
                            "request_rejected"
                        ),
                        "reason": (
                            "request_too_large"
                        ),
                        "http_method": (
                            request.method
                        ),
                        "http_path": (
                            request.url.path
                        ),
                        "content_length": (
                            content_length_bytes
                        ),
                        "request_id": request_id,
                    },
                )

                return JSONResponse(
                    status_code=413,
                    content={
                        "error": {
                            "code": (
                                "request_too_large"
                            ),
                            "message": (
                                "Request body "
                                "exceeds the maximum "
                                "allowed size."
                            ),
                        }
                    },
                )

        return await call_next(
            request
        )


class RequestLoggingMiddleware(
    BaseHTTPMiddleware
):
    """
    Logs HTTP request metadata.

    Request bodies and sensitive headers are
    intentionally never logged.

    Structured metadata is attached to each
    LogRecord through the `extra` argument.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:

        request_id = getattr(
            request.state,
            "request_id",
            None,
        )

        if request_id is None:

            request_id = str(
                uuid.uuid4()
            )

            request.state.request_id = (
                request_id
            )

        start_time = time.perf_counter()

        try:

            response = await call_next(
                request
            )

        except Exception:

            duration_ms = (
                time.perf_counter()
                - start_time
            ) * 1000

            get_metrics_registry().record_http_request(
                status_code=500,
                duration_ms=duration_ms,
            )

            logger.exception(
                (
                    "request_failed "
                    "method=%s path=%s "
                    "duration_ms=%.2f "
                    "request_id=%s"
                ),
                request.method,
                request.url.path,
                duration_ms,
                request_id,
                extra={
                    "event": "request_failed",
                    "http_method": (
                        request.method
                    ),
                    "http_path": (
                        request.url.path
                    ),
                    "duration_ms": (
                        round(
                            duration_ms,
                            2,
                        )
                    ),
                    "request_id": request_id,
                },
            )

            raise

        duration_ms = (
            time.perf_counter()
            - start_time
        ) * 1000

        get_metrics_registry().record_http_request(
            status_code=response.status_code,
            duration_ms=duration_ms,
        )

        logger.info(
            (
                "request_completed "
                "method=%s path=%s "
                "status=%d "
                "duration_ms=%.2f "
                "request_id=%s"
            ),
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            request_id,
            extra={
                "event": "request_completed",
                "http_method": (
                    request.method
                ),
                "http_path": (
                    request.url.path
                ),
                "http_status": (
                    response.status_code
                ),
                "duration_ms": (
                    round(
                        duration_ms,
                        2,
                    )
                ),
                "request_id": request_id,
            },
        )

        return response